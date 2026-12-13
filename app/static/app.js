"use strict";
// All API requests use the same server that serves this page.
const $ = id => document.getElementById(id);
const books = {vocab: [], phrase: []};
const selected = {vocab: new Set(), phrase: new Set()};
let busy = false;
let booksReady = false;
let resultPayload = null;
let learningWords = [];
const selectedLearningWords = new Set();
const learningCheckboxes = new Map();
function message(error = "", status = "") {
  $("error").textContent = error;
  $("error").hidden = !error;
  $("status").textContent = status;
}
function invalidate() {
  resultPayload = null;
  $("results").hidden = true;
  $("csv").disabled = true;
  selectedLearningWords.clear(); learningWords = []; learningCheckboxes.clear(); updatePrintCount();
  if (!busy) message();
}
function renderBooks(kind) {
  const list = $(`${kind}-books`);
  const chips = $(`${kind}-selected`);
  list.replaceChildren(); chips.replaceChildren();
  $(`${kind}-count`).textContent = `${selected[kind].size} / 3`;
  const query = $(`${kind}-search`).value.trim().toLocaleLowerCase();
  const visible = books[kind].filter(book => book.name.toLocaleLowerCase().includes(query));
  if (!visible.length) {
    const p = document.createElement("p");
    p.textContent = books[kind].length ? "該当する教材がありません。" : "登録教材がありません。";
    list.append(p);
  }
  for (const book of visible) {
    const label = document.createElement("label"); label.className = "book-option";
    const checkbox = document.createElement("input"); checkbox.type = "checkbox";
    checkbox.checked = selected[kind].has(book.id);
    checkbox.disabled = busy || (!checkbox.checked && selected[kind].size >= 3);
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) selected[kind].add(book.id); else selected[kind].delete(book.id);
      invalidate(); renderBooks(kind);
    });
    label.append(checkbox, document.createTextNode(book.name)); list.append(label);
  }
  for (const book of books[kind].filter(book => selected[kind].has(book.id))) {
    const chip = document.createElement("button"); chip.type = "button"; chip.className = "chip";
    chip.textContent = `${book.name} ×`; chip.setAttribute("aria-label", `${book.name}の選択を解除`);
    chip.disabled = busy;
    chip.addEventListener("click", () => {selected[kind].delete(book.id); invalidate(); renderBooks(kind);});
    chips.append(chip);
  }
}
function setBusy(value) {
  busy = value;
  $("text").disabled = value;
  $("exclude-basic-words").disabled = value;
  $("reload").disabled = value;
  $("analyze").disabled = value || !booksReady;
  $("csv").disabled = value || !resultPayload;
  updatePrintCount();
  $("analysis-form").setAttribute("aria-busy", String(value));
  for (const kind of ["vocab", "phrase"]) renderBooks(kind);
}
async function errorFor(response) {
  let detail;
  try {detail = (await response.json()).detail;} catch {detail = null;}
  if (response.status === 404) return "選択した教材が見つかりません。一覧を再読み込みして選び直してください。";
  if (response.status === 422) return "入力内容を確認してください。英文と、各種類3冊以内の教材選択が必要です。";
  if (response.status >= 500) return "サーバーで処理に失敗しました。時間をおいて再実行してください。";
  return typeof detail === "string" ? detail : `処理に失敗しました（${response.status}）。`;
}
async function loadBooks() {
  booksReady = false; invalidate(); setBusy(true);
  $("books-status").textContent = "教材一覧を取得しています…";
  try {
    const responses = await Promise.all([fetch("/vocab-books"), fetch("/phrase-books")]);
    for (const response of responses) if (!response.ok) throw new Error(await errorFor(response));
    const [vocab, phrase] = await Promise.all(responses.map(response => response.json()));
    for (const [kind, data] of [["vocab", vocab], ["phrase", phrase]]) {
      if (!Array.isArray(data) || !data.every(book => Number.isInteger(book.id) && typeof book.name === "string")) throw new Error("教材一覧の形式が正しくありません。");
      books[kind] = data;
      selected[kind] = new Set([...selected[kind]].filter(id => data.some(book => book.id === id)));
    }
    booksReady = true;
    $("books-status").textContent = vocab.length || phrase.length ? "使用する教材にチェックを入れてください。" : "教材が未登録です。先に教材を登録してください。";
  } catch (error) {
    $("books-status").textContent = "教材一覧を取得できませんでした。再読み込みできます。";
    message(error instanceof TypeError ? "サーバーに接続できません。起動状態を確認してください。" : error.message);
  } finally {setBusy(false);}
}
function table(target, headings, rows) {
  const container = $(target); container.replaceChildren();
  if (!rows.length) {const p = document.createElement("p"); p.textContent = "該当なし"; container.append(p); return;}
  const wrap = document.createElement("div"); wrap.className = "table-wrap";
  const element = document.createElement("table");
  const head = document.createElement("thead"), header = document.createElement("tr");
  for (const heading of headings) {const th = document.createElement("th"); th.scope = "col"; th.textContent = heading; header.append(th);}
  head.append(header); element.append(head);
  const body = document.createElement("tbody");
  for (const row of rows) {const tr = document.createElement("tr"); for (const value of row) {const td = document.createElement("td"); if (value instanceof Node) td.append(value); else td.textContent = String(value); tr.append(td);} body.append(tr);}
  element.append(body); wrap.append(element); container.append(wrap);
}
function renderResult(data, metadata = {books: [], unavailable: false}) {
  const sourceNames = (sources, expression) => (sources[expression] || []).map(book => book.name + (book.entry_numbers?.length ? `（${book.entry_numbers.join("・")}番）` : "")).join("、") || "なし";
  const summary = $("summary"); summary.replaceChildren();
  const score = document.createElement("strong"); score.textContent = `${data.coverage}%`;
  summary.append(document.createTextNode("全選択教材のカバー率　"), score, document.createTextNode(`　${data.covered_count} / ${data.target_count}語`));
  const note = document.createElement("p"); note.textContent = "除外語を除いた出現位置が分母です。熟語は固定語部分をカバーとして数え、教材間の重複は二重に数えません。"; summary.append(note);
  table("book-coverages", ["種類", "教材名", "カバー語数", "カバー率"], [
    ...data.vocab_book_coverages.map(book => ["単語帳", book.name, book.covered_count, `${book.coverage}%`]),
    ...data.phrase_book_coverages.map(book => ["熟語帳", book.name, book.covered_count, `${book.coverage}%`])]);
  learningWords = buildLearningWords(data, metadata);
  selectedLearningWords.clear();
  renderLearningWords();
  if (data.basic_word_filter) {
    const note = document.createElement("p");
    note.textContent = "基本語除外は全体分析CSVに適用しています。この選択欄には、省いた基本語も表示しています。";
    $("unknown").prepend(note);
  }
  table("phrases", ["教材の表現", "出現回数", "掲載元"], data.found_phrases.map(phrase => [phrase, data.phrase_frequency[phrase], sourceNames(data.phrase_sources, phrase)]));
  table("matches", ["教材の表現", "本文の検出箇所"], data.phrase_matches.map(match => [match.phrase, match.text]));
  const statuses = {rule_available: "照合ルールあり", unsupported: "未対応"};
  table("support", ["教材の表現", "状態", "説明"], Object.entries(data.phrase_support).map(([phrase, item]) => [phrase, statuses[item.status] || "要確認", item.status === "rule_available" ? "本文によって見逃し・誤検出があるため、検出箇所を確認してください。" : "教材表記に未対応の部分があります。"]));
  $("results").hidden = false;
  $("results").focus();
}
$("analysis-form").addEventListener("submit", async event => {
  event.preventDefault(); if (busy || !booksReady) return;
  const payload = {text: $("text").value, vocab_book_ids: [...selected.vocab], phrase_book_ids: [...selected.phrase], exclude_basic_words: $("exclude-basic-words").checked};
  invalidate();
  if (!payload.text.trim()) {message("英文を入力してください。"); return;}
  if (!payload.vocab_book_ids.length && !payload.phrase_book_ids.length) {message("単語帳か熟語帳を1冊以上選択してください。"); return;}
  setBusy(true); message("", "分析しています。長文は数秒〜十数秒かかることがあります…");
  try {
    const response = await fetch("/analyze", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)});
    if (!response.ok) throw new Error(await errorFor(response));
    const data = await response.json();
    const metadata = await loadWordMetadata(payload.vocab_book_ids);
    renderResult(data, metadata); resultPayload = payload;
    message("", metadata.unavailable ? "分析は完了しました。意味・ページを取得できなかったため、未登録として表示しています。" : "分析が完了しました。");
  } catch (error) {$("results").hidden = true; message(error instanceof TypeError ? "通信に失敗しました。サーバーの起動状態を確認してください。" : error.message);}
  finally {setBusy(false);}
});
$("csv").addEventListener("click", async () => {
  if (busy || !resultPayload) return;
  setBusy(true); message("", "CSVを作成しています…");
  try {
    const response = await fetch("/analyze/csv", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(resultPayload)});
    if (!response.ok) throw new Error(await errorFor(response));
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement("a"); link.href = url; link.download = "analysis.csv"; document.body.append(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000); message("", "CSVの保存を開始しました。");
  } catch (error) {message(error instanceof TypeError ? "CSVの取得中に通信が切れました。再実行できます。" : error.message);}
  finally {setBusy(false);}
});
$("text").addEventListener("input", invalidate);
for (const kind of ["vocab", "phrase"]) $(`${kind}-search`).addEventListener("input", () => renderBooks(kind));
$("reload").addEventListener("click", loadBooks);
loadBooks();

$("exclude-basic-words").addEventListener("change", invalidate);

// One selection state drives both the learning CSV and the printable list.
async function loadWordMetadata(bookIds) {
  try {
    const entries = await Promise.all(bookIds.map(async id => {
      const response = await fetch(`/vocab-books/${id}/words`);
      if (!response.ok) throw new Error("単語情報を取得できませんでした。");
      const words = await response.json();
      if (!Array.isArray(words)) throw new Error("単語情報の形式が正しくありません。");
      return {id, words: new Map(words.map(item => [item.word, item]))};
    }));
    return {books: entries, unavailable: false};
  } catch {
    return {books: [], unavailable: true};
  }
}
function buildLearningWords(data, metadata) {
  // Basic-word filtering changes the analysis view, not eligibility for learning.
  const restored = Object.keys(data.basic_word_filter?.excluded_word_frequency || {});
  const listed = new Set(data.expected_words);
  const words = [...new Set([...data.expected_words, ...data.unknown_words, ...restored])].sort();
  return words.map(word => {
    const sources = (data.word_sources[word] || []).map(source => {
      const item = metadata.books.find(book => book.id === source.id)?.words.get(word);
      return {...source, meaning: item?.meaning || "", page: item?.page ?? null};
    });
    // Meanings currently belong to words, not to each textbook entry.
    const meaning = [...new Set(sources.map(source => source.meaning).filter(Boolean))].join(" / ");
    return {word, listed: listed.has(word), meaning, sources};
  });
}
function sourceText(item) {
  return item.sources.map(source => source.name).join("、");
}
function pageText(item) {
  return item.sources.filter(source => source.page != null)
    .map(source => `${source.name}: ${source.page}`).join(" / ");
}
function renderLearningWords() {
  learningCheckboxes.clear();
  for (const [target, listed] of [["expected", true], ["unknown", false]]) {
    const container = $(target); container.replaceChildren();
    const items = learningWords.filter(item => item.listed === listed);
    if (!items.length) {
      const empty = document.createElement("p"); empty.textContent = "該当なし";
      container.append(empty); continue;
    }
    const list = document.createElement("ul"); list.className = "learning-word-grid";
    for (const item of items) {
      const row = document.createElement("li"); row.className = "learning-word-item";
      // Native label activation keeps word/space clicks and keyboard selection
      // on the same checkbox change handler, without double-toggling.
      const label = document.createElement("label"); label.className = "learning-word-option";
      const checkbox = document.createElement("input"); checkbox.type = "checkbox";
      checkbox.checked = selectedLearningWords.has(item.word);
      checkbox.setAttribute("aria-label", `${item.word}を学習リストに追加`);
      checkbox.addEventListener("change", () => {
        if (checkbox.checked) selectedLearningWords.add(item.word);
        else selectedLearningWords.delete(item.word);
        updatePrintCount();
      });
      const word = document.createElement("span"); word.className = "learning-word-name";
      word.textContent = item.word;
      label.append(checkbox, word); row.append(label);
      learningCheckboxes.set(item.word, checkbox);
      // Metadata remains available without making every word a tall table row.
      // Keep the disclosure outside the label so opening it never selects a word.
      if (item.listed || item.meaning || item.sources.length) {
        const details = document.createElement("details"); details.className = "learning-word-details";
        const summary = document.createElement("summary"); summary.textContent = "意味・掲載元を見る";
        details.append(summary);
        for (const [name, value] of [
          ["意味（登録情報）", item.meaning || (item.listed ? "未登録" : "")],
          ["掲載元教材", sourceText(item) || "なし"],
          ["掲載ページ", pageText(item) || (item.listed ? "未登録" : "")],
        ]) {
          const line = document.createElement("p"); line.textContent = `${name}：${value}`;
          details.append(line);
        }
        row.append(details);
      }
      list.append(row);
    }
    container.append(list);
  }
  updatePrintCount();
}
function updatePrintCount() {
  const empty = selectedLearningWords.size === 0;
  $("print-unknown").disabled = busy || empty;
  $("selected-csv").disabled = busy || empty;
  $("print-count").textContent = `${selectedLearningWords.size}語を選択しています。`;
  for (const [id, listed] of [["select-listed", true], ["select-unlisted", false]])
    $(id).disabled = busy || !learningWords.some(item => item.listed === listed);
  $("select-all").disabled = busy || !learningWords.length;
  $("clear-selection").disabled = busy || empty;
  for (const checkbox of learningCheckboxes.values()) checkbox.disabled = busy;
}
function selectLearningWords(kind) {
  if (busy) return;
  if (kind === "clear") selectedLearningWords.clear();
  else for (const item of learningWords)
    if (kind === "all" || (kind === "listed" ? item.listed : !item.listed))
      selectedLearningWords.add(item.word);
  for (const [word, checkbox] of learningCheckboxes)
    checkbox.checked = selectedLearningWords.has(word);
  updatePrintCount();
}
function selectedLearningRows() {
  return learningWords.filter(item => selectedLearningWords.has(item.word));
}
function learningCsv(items) {
  const cell = value => {
    let text = String(value ?? "");
    // Match the existing export's spreadsheet-formula protection.
    if (/^[=+\-@]/.test(text.trimStart()) || /^[\t\r\n]/.test(text)) text = "'" + text;
    return '"' + text.replaceAll('"', '""') + '"';
  };
  const rows = [["単語", "掲載状況", "意味", "掲載元教材", "掲載ページ", "メモ"],
    ...items.map(item => [item.word, item.listed ? "掲載あり" : "未掲載", item.meaning,
      sourceText(item), pageText(item), ""])];
  return "\ufeff" + rows.map(row => row.map(cell).join(",")).join("\r\n") + "\r\n";
}
$("selected-csv").addEventListener("click", () => {
  if (busy || !selectedLearningWords.size) return;
  const url = URL.createObjectURL(new Blob([learningCsv(selectedLearningRows())], {type: "text/csv;charset=utf-8"}));
  const link = document.createElement("a"); link.href = url; link.download = "learning-words.csv";
  document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  message("", "選択した単語のCSV保存を開始しました。");
});
for (const [id, kind] of [["select-listed", "listed"], ["select-unlisted", "unlisted"],
    ["select-all", "all"], ["clear-selection", "clear"]])
  $(id).addEventListener("click", () => selectLearningWords(kind));
$("print-unknown").addEventListener("click", () => {
  if (busy || !selectedLearningWords.size) return;
  table("unknown-print-table", ["No.", "単語", "意味", "掲載元教材", "掲載ページ", "メモ"],
    selectedLearningRows().map((item, index) => [index + 1, item.word, item.meaning,
      sourceText(item), pageText(item), ""]));
  window.print();
});
