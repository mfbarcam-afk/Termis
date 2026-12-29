// Termis: the part that lives in your spreadsheet
// 1) Paste this code into Extensions > Apps Script of a new sheet
// 2) Write your name and time zone below and run the "setUp" function once
// 3) Deploy as a web app
const NAME = "";  // for the briefing greeting, for example "Anna"
const TIME_ZONE = "Europe/Madrid";  // change it to yours, for example "Europe/London"
const MONTHS = ["January", "February", "March", "April", "May", "June", "July",
                "August", "September", "October", "November", "December"];

function doPost(e) {
  const data = JSON.parse(e.postData.contents);
  const key = PropertiesService.getScriptProperties().getProperty("KEY");

  // If the key doesn't match, nothing happens
  if (!key || data.key !== key) {
    return output("Wrong key");
  }

  const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName("Transactions");

  // Summary request: calculated and returned as text
  if (data.action === "summary") {
    return output(buildSummary(sheet, data.period));
  }

  // Delete request: removes the last row and says which it was
  if (data.action === "delete") {
    return output(deleteLast(sheet));
  }

  // Budget request: returns the state of the month
  if (data.action === "budget") {
    return output(budgetText(sheet));
  }

  // Briefing of the day, for /today
  if (data.action === "today") {
    return output(briefingText(sheet.getParent(), todayHere()));
  }

  // Briefing and reminders, for the notifier
  if (data.action === "alerts") {
    return output(JSON.stringify(alertData(sheet.getParent())));
  }

  // A specific day, and the last transaction (without deleting it)
  if (data.action === "day") {
    const date = readDate(data.date);
    return output(date ? briefingText(sheet.getParent(), date, true) : "Invalid date.");
  }
  if (data.action === "last") {
    return output(lastText(sheet));
  }

  // Data for the month-end forecast
  if (data.action === "forecast") {
    return output(JSON.stringify(forecastData(sheet)));
  }

  // Trainer
  if (data.action === "training") {
    return output(JSON.stringify(trainingData(sheet.getParent())));
  }
  if (data.action === "log_workout") {
    return output(logWorkout(sheet.getParent(), data));
  }

  // Study plan
  if (data.action === "study") {
    return output(JSON.stringify(studyData(sheet.getParent())));
  }
  if (data.action === "log_study") {
    return output(logStudy(sheet.getParent(), data));
  }

  // Reminders from Telegram
  if (data.action === "remind") {
    return output(addReminder(sheet.getParent(), data));
  }
  if (data.action === "list") {
    return output(pendingText(sheet.getParent()));
  }
  if (data.action === "remove") {
    return output(removeReminder(sheet.getParent(), Number(data.number)));
  }

  // Anything else that isn't an expense or an income is not logged
  if (data.type !== "Expense" && data.type !== "Income") {
    return output("Unknown command");
  }

  const amount = Number(data.amount);
  if (!(amount > 0 && amount < 1000000)) {
    return output("Invalid data.");
  }
  // The apostrophe stores texts as text, never as a formula
  sheet.appendRow([new Date(), data.type, amount, "'" + String(data.description || ""),
                   "'" + String(data.category || "")]);
  // After logging an expense, warns if the budget is close or exceeded
  let warning = "";
  if (data.type === "Expense") {
    warning = budgetWarning(sheet, data.category);
  }
  return output(warning ? "OK\n" + warning : "OK");
}

function output(text) {
  return ContentService.createTextOutput(text);
}

function buildSummary(sheet, period) {
  // Today's date, as text: 2026-12-06
  const today = todayHere();
  const [y, m, d] = today.split("-").map(Number);

  // Since when it counts and how it is titled
  let start, title;
  if (period === "week") {
    const daysSinceMonday = (new Date(Date.UTC(y, m - 1, d)).getUTCDay() + 6) % 7;
    const monday = new Date(Date.UTC(y, m - 1, d - daysSinceMonday));
    start = monday.toISOString().slice(0, 10);
    title = "Week from " + monday.getUTCDate() + " " + MONTHS[monday.getUTCMonth()] +
            " to " + d + " " + MONTHS[m - 1];
  } else {
    start = today.slice(0, 8) + "01";
    title = MONTHS[m - 1] + " " + y;
  }

  // Goes through the rows and adds up (the first row is the headings)
  let income = 0;
  let expenses = 0;
  const byCategory = {};
  const rows = sheet.getDataRange().getValues().slice(1);
  for (const row of rows) {
    if (!(row[0] instanceof Date)) continue;
    const day = Utilities.formatDate(row[0], TIME_ZONE, "yyyy-MM-dd");
    if (day < start || day > today) continue;
    const amount = Number(row[2]);
    if (isNaN(amount)) continue;
    if (row[1] === "Income") {
      income += amount;
    } else if (row[1] === "Expense") {
      expenses += amount;
      const category = row[4] || "no category";
      byCategory[category] = (byCategory[category] || 0) + amount;
    }
  }

  // Builds the text, with categories from highest to lowest spending
  const lines = [title,
                 "Income: " + euros(income),
                 "Expenses: " + euros(expenses),
                 "Balance: " + euros(income - expenses)];
  const categories = Object.keys(byCategory).sort((a, b) => byCategory[b] - byCategory[a]);
  if (categories.length > 0) {
    lines.push("", "Spending by category:");
    for (const c of categories) {
      lines.push(c + ": " + euros(byCategory[c]));
    }
  }
  return lines.join("\n");
}

// Writes a number as €1,234.50
function euros(n) {
  n = Math.round(n * 100) / 100;
  const [whole, decimals] = Math.abs(n).toFixed(2).split(".");
  return (n < 0 ? "-" : "") + "€" + whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",") + "." + decimals;
}

// Deletes the last row of Transactions and returns what it deleted
function deleteLast(sheet) {
  const last = sheet.getLastRow();
  if (last < 2) return "There is nothing to delete.";
  const row = sheet.getRange(last, 1, 1, 5).getValues()[0];
  sheet.deleteRow(last);
  return "Deleted: " + row[1] + " of " + euros(Number(row[2])) + " (" + (row[4] || row[3]) + ")";
}

// Reads the Budgets tab: category and monthly limit
function limits(sheet) {
  const tab = sheet.getParent().getSheetByName("Budgets");
  const result = {};
  if (!tab) return result;
  for (const row of tab.getDataRange().getValues().slice(1)) {
    const category = String(row[0]).trim().toLowerCase();
    const limit = Number(row[1]);
    if (category && limit > 0) result[category] = limit;
  }
  return result;
}

// Adds up what was spent this month in each category
function monthSpending(sheet) {
  const today = todayHere();
  const start = today.slice(0, 8) + "01";
  const total = {};
  for (const row of sheet.getDataRange().getValues().slice(1)) {
    if (!(row[0] instanceof Date) || row[1] !== "Expense") continue;
    const day = Utilities.formatDate(row[0], TIME_ZONE, "yyyy-MM-dd");
    const amount = Number(row[2]);
    if (day < start || day > today || isNaN(amount)) continue;
    const category = row[4] || "no category";
    total[category] = (total[category] || 0) + amount;
  }
  return total;
}

// Warning on reaching 80 % of the limit or going over
function budgetWarning(sheet, category) {
  const limit = limits(sheet)[category];
  if (!limit) return "";
  const spent = monthSpending(sheet)[category] || 0;
  const percent = Math.round(spent / limit * 100);
  const detail = euros(spent) + " of " + euros(limit) + " (" + percent + " %)";
  if (spent > limit) return "Warning: you are over budget in " + category + ": " + detail;
  if (percent >= 80) return "Warning: you are close to the limit in " + category + ": " + detail;
  return "";
}

// Text for /budget
function budgetText(sheet) {
  const limit = limits(sheet);
  const categories = Object.keys(limit);
  if (categories.length === 0) return "No budgets. Fill in the Budgets tab.";
  const spent = monthSpending(sheet);
  const lines = ["Budgets this month"];
  for (const c of categories) {
    const s = spent[c] || 0;
    lines.push(c + ": " + euros(s) + " of " + euros(limit[c]) + " (" + Math.round(s / limit[c] * 100) + " %)");
  }
  return lines.join("\n");
}

const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

// Trims and lower-cases: " Monday " -> "monday"
function clean(text) {
  return String(text).trim().toLowerCase();
}

// Turns "9:00", "09:00" or "9:00:00" into "09:00" (or null if not valid)
function readTime(text) {
  const r = /^(\d{1,2}):(\d{2})(:\d{2})?$/.exec(String(text).trim());
  if (!r || Number(r[1]) > 23 || Number(r[2]) > 59) return null;
  return r[1].padStart(2, "0") + ":" + r[2];
}

// Turns "15/12/2026" (day/month/year) or "2026-12-15" into "2026-12-15" (or null if not valid)
function readDate(text) {
  text = String(text).trim();
  let y, m, d;
  let r = /^(\d{1,2})\/(\d{1,2})\/(\d{2}|\d{4})$/.exec(text);
  if (r) {
    d = Number(r[1]);
    m = Number(r[2]);
    y = Number(r[3]);
    if (y < 100) y += 2000;
  } else {
    r = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(text);
    if (!r) return null;
    y = Number(r[1]);
    m = Number(r[2]);
    d = Number(r[3]);
  }
  const f = new Date(Date.UTC(y, m - 1, d));
  if (f.getUTCFullYear() !== y || f.getUTCMonth() !== m - 1 || f.getUTCDate() !== d) return null;
  return f.toISOString().slice(0, 10);
}

// Today's date in your time zone, as text: 2026-12-25
function todayHere() {
  return Utilities.formatDate(new Date(), TIME_ZONE, "yyyy-MM-dd");
}

// Reads a tab as it looks on screen (null if it doesn't exist)
function readTab(book, name) {
  const tab = book.getSheetByName(name);
  return tab ? tab.getDataRange().getDisplayValues() : null;
}

// Schedule blocks of a day, joining equal consecutive rows
function scheduleBlocks(book, day) {
  const values = readTab(book, "Schedule");
  if (!values) return ["The Schedule tab is missing."];
  const titles = values[0].map(clean);
  const startColumn = titles.indexOf("start");
  const dayColumn = titles.indexOf(clean(day));
  if (startColumn < 0 || dayColumn < 0) return ["Check the headings of the Schedule tab."];

  const rows = values.slice(1)
    .map(v => ({ time: readTime(v[startColumn]), what: String(v[dayColumn]).trim() }))
    .filter(f => f.time)
    .sort((a, b) => a.time.localeCompare(b.time));

  const lines = [];
  let previous = "";
  for (const f of rows) {
    const firstNight = f.time === "00:00" && clean(f.what) === "sleep";
    if (f.what && f.what !== previous && !firstNight) lines.push(f.time + " " + f.what);
    previous = f.what;
  }
  return lines;
}

// Exercise routine of a day
function exerciseLines(book, day) {
  const values = readTab(book, "Exercise");
  if (!values) return ["Exercise", "The Exercise tab is missing."];
  const row = values.slice(1).find(v => clean(v[0]) === clean(day));
  if (!row) return ["Exercise", "Nothing for today."];
  const lines = ["Exercise: " + row[1]];
  if (String(row[2] || "").trim()) lines.push(String(row[2]).trim());
  return lines;
}

// Reads the Reminders tab. Returns the valid ones and the rows it doesn't understand
function readReminders(book) {
  const values = readTab(book, "Reminders");
  const rows = [];
  const bad = [];
  if (!values) return { rows: rows, bad: bad, missing: true };
  values.slice(1).forEach((v, i) => {
    if (v.slice(0, 3).every(c => String(c).trim() === "")) return;
    const date = readDate(v[0]);
    const time = String(v[1]).trim() === "" ? "" : readTime(v[1]);
    const text = String(v[2]).trim();
    if (!date || time === null || !text) {
      bad.push(i + 2);
      return;
    }
    rows.push({ date: date, time: time, text: text, row: i + 2 });
  });
  return { rows: rows, bad: bad, missing: false };
}

// The message of the day
// dayOnly: title with the weekday instead of the greeting
function briefingText(book, today, dayOnly) {
  const [y, m, d] = today.split("-").map(Number);
  const day = DAYS[new Date(Date.UTC(y, m - 1, d)).getUTCDay()];
  const date = d + " " + MONTHS[m - 1];

  const title = dayOnly ? day + " " + date : "Good morning" + (NAME ? ", " + NAME : "") + ", " + date;
  const lines = [title, "", "Schedule"];
  lines.push(...scheduleBlocks(book, day));
  lines.push("");
  lines.push(...exerciseLines(book, day));

  const reminders = readReminders(book);
  const ofToday = reminders.rows.filter(f => f.date === today)
    .sort((a, b) => (a.time || "99:99").localeCompare(b.time || "99:99"));
  lines.push("", "Reminders");
  if (reminders.missing) lines.push("The Reminders tab is missing.");
  else if (ofToday.length === 0) lines.push("None");
  else lines.push(...ofToday.map(f => (f.time || "During the day:") + " " + f.text));
  if (reminders.bad.length > 0) {
    lines.push("", "I don't understand rows " + reminders.bad.join(", ") + " in Reminders. Check date and time.");
  }
  return lines.join("\n");
}

// What the notifier needs: the briefing and today's and tomorrow's timed reminders
function alertData(book) {
  const today = todayHere();
  const [y, m, d] = today.split("-").map(Number);
  const tomorrow = new Date(Date.UTC(y, m - 1, d + 1)).toISOString().slice(0, 10);
  const reminders = readReminders(book).rows
    .filter(f => f.time && (f.date === today || f.date === tomorrow));
  return { date: today, briefing: briefingText(book, today), reminders: reminders };
}

// "2026-12-25" -> "25/12/2026"
function shortDate(date) {
  return date.split("-").reverse().join("/");
}

// Writes a reminder in the first free row
function addReminder(book, data) {
  const tab = book.getSheetByName("Reminders");
  if (!tab) return "The Reminders tab is missing.";
  const date = readDate(data.date);
  const time = data.time ? readTime(data.time) : "";
  const text = String(data.text || "").trim();
  if (!date || time === null || !text) return "Invalid data.";
  // The apostrophe stores each value as text, never as a formula
  tab.getRange(tab.getLastRow() + 1, 1, 1, 3)
    .setValues([["'" + shortDate(date), time ? "'" + time : "", "'" + text]]);
  return "OK";
}

// Reminders from today onwards, sorted. The list and /remove use the same order
function sortedPending(book) {
  const today = todayHere();
  return readReminders(book).rows
    .filter(f => f.date >= today)
    .sort((a, b) => (a.date + (a.time || "99:99")).localeCompare(b.date + (b.time || "99:99")));
}

function describe(f) {
  return shortDate(f.date) + " " + (f.time || "(no time)") + " " + f.text;
}

function pendingText(book) {
  const list = sortedPending(book);
  if (list.length === 0) return "You have no pending reminders.";
  return "Pending reminders\n" + list.map((f, i) => (i + 1) + ". " + describe(f)).join("\n");
}

function removeReminder(book, number) {
  const f = sortedPending(book)[number - 1];
  if (!f) return "There is no reminder with that number. See /reminders.";
  book.getSheetByName("Reminders").deleteRow(f.row);
  return "Removed: " + describe(f);
}

// Describes the last row of Transactions, without deleting it
function lastText(sheet) {
  const last = sheet.getLastRow();
  if (last < 2) return "There is nothing to delete.";
  const row = sheet.getRange(last, 1, 1, 5).getValues()[0];
  return "Last: " + row[1] + " of " + euros(Number(row[2])) + " (" + (row[4] || row[3]) + ")";
}

// ---------- Study plan ----------

// Returns the tab; if it doesn't exist, creates it with its headings
function tabWithTitles(book, name, titles) {
  let tab = book.getSheetByName(name);
  if (!tab) {
    tab = book.insertSheet(name);
    tab.getRange(1, 1, 1, titles.length).setValues([titles]).setFontWeight("bold");
    tab.setFrozenRows(1);
  }
  return tab;
}

// Times of an activity in the Schedule, by day: [["06:15", "08:00"], ...]
function slotsOf(book, activity) {
  const slots = {};
  const values = readTab(book, "Schedule");
  if (!values) return slots;
  const titles = values[0].map(clean);
  const startColumn = titles.indexOf("start");
  if (startColumn < 0) return slots;
  for (const day of DAYS) {
    const dayColumn = titles.indexOf(clean(day));
    if (dayColumn < 0) continue;
    const rows = values.slice(1)
      .map(v => ({ time: readTime(v[startColumn]), what: clean(v[dayColumn]) }))
      .filter(f => f.time)
      .sort((a, b) => a.time.localeCompare(b.time));
    const blocks = [];
    let from = null;
    for (const f of rows) {
      if (f.what === activity && !from) from = f.time;
      if (f.what !== activity && from) {
        blocks.push([from, f.time]);
        from = null;
      }
    }
    if (from) blocks.push([from, "24:00"]);
    slots[day] = blocks;
  }
  return slots;
}

function studyData(book) {
  const exams = tabWithTitles(book, "Exams", ["Subject", "Date", "Topics", "Difficulty (1-3)"]);
  const sessions = tabWithTitles(book, "Sessions", ["Date", "Subject", "Task", "Done"]);
  const result = { slots: slotsOf(book, "study"), exams: [], done: [], bad: [] };

  exams.getDataRange().getDisplayValues().slice(1).forEach((v, i) => {
    if (v.slice(0, 4).every(c => String(c).trim() === "")) return;
    const subject = String(v[0]).trim();
    const date = readDate(v[1]);
    const topics = String(v[2]).trim();
    const difficulty = String(v[3]).trim() === "" ? 2 : Number(v[3]);
    if (!subject || !date || !topics || ![1, 2, 3].includes(difficulty)) {
      result.bad.push(i + 2);
      return;
    }
    result.exams.push({ subject: subject, date: date, topics: topics, difficulty: difficulty });
  });

  sessions.getDataRange().getDisplayValues().slice(1).forEach(v => {
    const date = readDate(v[0]);
    if (!date) return;
    result.done.push({ date: date, subject: String(v[1]).trim(), task: String(v[2]).trim(),
                       done: clean(v[3]) === "yes" });
  });
  return result;
}

function logStudy(book, data) {
  const tab = tabWithTitles(book, "Sessions", ["Date", "Subject", "Task", "Done"]);
  const date = readDate(data.date);
  if (!date || !Array.isArray(data.rows) || data.rows.length === 0) return "Invalid data.";
  // The apostrophe stores each value as text, never as a formula
  const rows = data.rows.map(f => ["'" + shortDate(date), "'" + String(f.subject),
                                   "'" + String(f.task), f.done ? "yes" : "no"]);
  tab.getRange(tab.getLastRow() + 1, 1, rows.length, 4).setValues(rows);
  return "OK";
}

// ---------- Month-end forecast ----------

// Recent transactions, fixed expenses and income, and budgets
function forecastData(sheet) {
  const book = sheet.getParent();
  const today = todayHere();
  const [y, m, d] = today.split("-").map(Number);
  const since = new Date(Date.UTC(y, m - 1, d - 62)).toISOString().slice(0, 10);
  const result = { today: today, first: "", transactions: [], fixed: [], limits: limits(sheet), bad: [] };

  for (const row of sheet.getDataRange().getValues().slice(1)) {
    if (!(row[0] instanceof Date)) continue;
    const day = Utilities.formatDate(row[0], TIME_ZONE, "yyyy-MM-dd");
    const amount = Number(row[2]);
    if (day > today || isNaN(amount)) continue;
    if (!result.first || day < result.first) result.first = day;
    if (day >= since) {
      result.transactions.push({ date: day, type: row[1], amount: amount, category: String(row[4] || "") });
    }
  }

  const fixed = tabWithTitles(book, "Fixed", ["Name", "Type (Expense or Income)", "Amount"]);
  fixed.getDataRange().getValues().slice(1).forEach((v, i) => {
    if (v.slice(0, 3).every(c => String(c).trim() === "")) return;
    const type = clean(v[1]) === "expense" ? "Expense" : clean(v[1]) === "income" ? "Income" : "";
    const amount = typeof v[2] === "number" ? v[2] : textToNumber(v[2]);
    if (!type || !(amount > 0)) {
      result.bad.push(i + 2);
      return;
    }
    result.fixed.push({ type: type, amount: amount });
  });
  return result;
}

// "€1,200" is one thousand two hundred; "12,50" has decimals
function textToNumber(text) {
  const t = String(text).replace("€", "").trim();
  return Number(/^\d+,\d{1,2}$/.test(t) ? t.replace(",", ".") : t.replace(/,/g, ""));
}

// ---------- Trainer ----------

// Today's routine, when exercise ends and your history
function trainingData(book) {
  const today = todayHere();
  const [y, m, d] = today.split("-").map(Number);
  const day = DAYS[new Date(Date.UTC(y, m - 1, d)).getUTCDay()];
  const routines = readTab(book, "Exercise") || [];
  const row = routines.slice(1).find(v => clean(v[0]) === clean(day));
  const blocks = slotsOf(book, "exercise")[day] || [];
  const result = { routine: row ? String(row[1]).trim() : "",
                   end: blocks.length ? blocks[blocks.length - 1][1] : "", history: [] };
  tabWithTitles(book, "Workouts", ["Date", "Routine", "Result"])
    .getDataRange().getDisplayValues().slice(1).forEach(v => {
      const date = readDate(v[0]);
      if (date) result.history.push({ date: date, routine: String(v[1]).trim(), result: String(v[2]).trim() });
    });
  return result;
}

function logWorkout(book, data) {
  const tab = tabWithTitles(book, "Workouts", ["Date", "Routine", "Result"]);
  const date = readDate(data.date);
  if (!date || !data.routine || !data.result) return "Invalid data.";
  tab.getRange(tab.getLastRow() + 1, 1, 1, 3)
    .setValues([["'" + shortDate(date), "'" + String(data.routine), "'" + String(data.result)]]);
  return "OK";
}

// ---------- Setup (run once, by hand) ----------

// Creates a tab with examples, only if it doesn't exist
function createTab(book, name, rows) {
  if (book.getSheetByName(name)) return;
  const tab = book.insertSheet(name);
  const range = tab.getRange(1, 1, rows.length, rows[0].length);
  if (name === "Schedule") range.setNumberFormat("@");  // times as text
  range.setValues(rows);
  tab.getRange(1, 1, 1, rows[0].length).setFontWeight("bold");
  tab.setFrozenRows(1);
}

function setUp() {
  const book = SpreadsheetApp.getActiveSpreadsheet();
  book.setSpreadsheetLocale("en_GB");  // dates as day/month/year
  book.setSpreadsheetTimeZone(TIME_ZONE);

  createTab(book, "Transactions", [["Date", "Type", "Amount", "Description", "Category"]]);
  createTab(book, "Budgets", [["Category", "Monthly limit"], ["food", 150], ["leisure", 60]]);
  const week = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  const block = (time, weekday, weekend) => [time].concat(Array(5).fill(weekday), Array(2).fill(weekend));
  createTab(book, "Schedule", [["Start"].concat(week),
    block("07:00", "Breakfast", "Free"), block("08:00", "Study", "Free"),
    block("10:00", "Classes", "Free"), block("14:00", "Lunch", "Lunch"),
    block("15:00", "Free", "Free"), block("18:00", "Exercise", "Free"),
    block("19:00", "Free", "Free"), block("23:00", "Sleep", "Sleep")]);
  createTab(book, "Exercise", [["Day", "Routine", "Details"],
    ["Monday", "Strength", "3 rounds: 10 squats, 8 push-ups, 30 s plank"],
    ["Tuesday", "Easy run", "20 minutes at a talking pace"],
    ["Wednesday", "Strength", "3 rounds: 10 squats, 8 push-ups, 30 s plank"],
    ["Thursday", "Intervals", "6 x 200 m fast and 200 m walking"],
    ["Friday", "Strength", "3 rounds: 10 squats, 8 push-ups, 30 s plank"],
    ["Saturday", "Rest", ""], ["Sunday", "Rest", ""]]);
  createTab(book, "Reminders", [["Date", "Time", "Text"]]);
  createTab(book, "Exams", [["Subject", "Date", "Topics", "Difficulty (1-3)"]]);
  createTab(book, "Sessions", [["Date", "Subject", "Task", "Done"]]);
  createTab(book, "Workouts", [["Date", "Routine", "Result"]]);
  createTab(book, "Fixed", [["Name", "Type (Expense or Income)", "Amount"]]);

  // The key that protects your sheet is created automatically
  const properties = PropertiesService.getScriptProperties();
  if (!properties.getProperty("KEY")) {
    properties.setProperty("KEY", Utilities.getUuid() + Utilities.getUuid());
  }
  Logger.log("Your key (copy it and don't share it): " + properties.getProperty("KEY"));
}
