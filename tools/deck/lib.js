// Shared setup for the Truman deck: theme, layouts, helpers, references.
const path = require("path");
const fs = require("fs");
const sharp = require("sharp");
const pptxgen = require("pptxgenjs");

const THEME = {
  name: "Truman",
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  colors: {
    dk1: "22262A", lt1: "FFFFFF", dk2: "4A5056", lt2: "E9ECE6",
    accent1: "C93A2E", accent2: "3E6A86", accent3: "7A817C",
    accent4: "CFD3CD", accent5: "BFC4BD", accent6: "E4E7E2",
    hlink: "3E6A86", folHlink: "7A817C",
  },
};
const H = THEME.colors;
const MONO = "Courier New";

// References, IEEE style. `short` goes in slide footnotes, `full` in the reference list.
// Numbers are assigned in order of first citation.
const REFS = {
  longpre: {
    short: 'S. Longpre et al., "Entity-based knowledge conflicts in question answering," in Proc. EMNLP, 2021.',
    full: 'S. Longpre, K. Perisetla, A. Chen, N. Ramesh, C. DuBois, and S. Singh, "Entity-based knowledge conflicts in question answering," in Proc. EMNLP, 2021, arXiv:2109.05052.',
  },
  xie: {
    short: 'J. Xie et al., "Adaptive chameleon or stubborn sloth: LLMs in knowledge conflicts," in Proc. ICLR, 2024.',
    full: 'J. Xie, K. Zhang, J. Chen, R. Lou, and Y. Su, "Adaptive chameleon or stubborn sloth: Revealing the behavior of large language models in knowledge conflicts," in Proc. ICLR, 2024, arXiv:2305.13300.',
  },
  wan: {
    short: 'A. Wan, E. Wallace, and D. Klein, "What evidence do language models find convincing?," in Proc. ACL, 2024.',
    full: 'A. Wan, E. Wallace, and D. Klein, "What evidence do language models find convincing?," in Proc. ACL, 2024, arXiv:2402.11782.',
  },
  xusurvey: {
    short: 'R. Xu et al., "Knowledge conflicts for LLMs: A survey," arXiv:2403.08319, 2024.',
    full: 'R. Xu, Z. Qi, Z. Guo, C. Wang, H. Wang, Y. Zhang, and W. Xu, "Knowledge conflicts for LLMs: A survey," arXiv:2403.08319, Mar. 2024.',
  },
  openai: {
    short: 'OpenAI, "Securing our frontier model training environment," Oct. 23, 2026.',
    full: 'OpenAI, "Securing our frontier model training environment," OpenAI, Oct. 23, 2026. [Online]. Available: https://openai.com/index/securing-our-frontier-model-training-environment/',
  },
  anthropic: {
    short: 'Anthropic, "Investigating unintended model actions in our evaluations and internal use," Oct. 9, 2026.',
    full: 'Anthropic, "Investigating unintended model actions in our evaluations and internal use," Anthropic Research, Oct. 9, 2026. [Online]. Available: https://www.anthropic.com/research/investigating-unintended-model-actions',
  },
  gizmodo: {
    short: 'M. Pearl, "OpenAI built a giant fake internet for its agents to use and abuse safely," Gizmodo, Oct. 24, 2026.',
    full: 'M. Pearl, "OpenAI built a giant fake internet for its agents to use and abuse safely," Gizmodo, Oct. 24, 2026. [Online]. Available: https://gizmodo.com/openai-built-a-giant-fake-internet-for-its-agents-to-use-and-abuse-safely-2000830274',
  },
  mirror: {
    short: 'A. Selya and C. Qian, "Mirror Dimension for agents," Google Security Blog, Nov. 19, 2026.',
    full: 'A. Selya and C. Qian, "Mirror Dimension for agents: Evaluating browser-use agents without the web," Google Security Blog, Nov. 19, 2026. [Online]. Available: https://blog.google/security/mirror-dimension-for-agents/',
  },
  aisi: {
    short: 'O. Järviniemi et al., "Alignment investigation of Mythos 5\'s behaviour in UK AISI\'s July 2026 security incident," 2026.',
    full: 'O. Järviniemi, A. Souly, A. D\'Cruz, J. Taylor, X. Davies, and R. Kirk, "Alignment investigation of Mythos 5\'s behaviour in UK AISI\'s July 2026 security incident," arXiv:2611.10030, Nov. 2026.',
  },
  berglund: {
    short: 'L. Berglund et al., "Taken out of context: On measuring situational awareness in LLMs," arXiv:2309.00667, 2023.',
    full: 'L. Berglund, A. C. Stickland, M. Balesni, M. Kaufmann, M. Tong, T. Korbak, D. Kokotajlo, and O. Evans, "Taken out of context: On measuring situational awareness in LLMs," arXiv:2309.00667, Sep. 2023.',
  },
  sad: {
    short: 'R. Laine et al., "Me, myself, and AI: The Situational Awareness Dataset (SAD) for LLMs," in Proc. NeurIPS, 2024.',
    full: 'R. Laine, B. Chughtai, J. Betley, K. Hariharan, J. Scheurer, M. Balesni, M. Hobbhahn, A. Meinke, and O. Evans, "Me, myself, and AI: The Situational Awareness Dataset (SAD) for LLMs," in Proc. NeurIPS Datasets and Benchmarks Track, 2024, arXiv:2407.04694.',
  },
  needham: {
    short: 'J. Needham et al., "Large language models often know when they are being evaluated," arXiv:2505.23836, 2025.',
    full: 'J. Needham, G. Edkins, G. Pimpale, H. Bartsch, and M. Hobbhahn, "Large language models often know when they are being evaluated," arXiv:2505.23836, May 2025.',
  },
  apollo: {
    short: 'Apollo Research, "Claude Sonnet 3.7 (often) knows when it\'s in alignment evaluations," Mar. 17, 2025.',
    full: 'Apollo Research, "Claude Sonnet 3.7 (often) knows when it\'s in alignment evaluations," Apollo Research Blog, Mar. 17, 2025. [Online]. Available: https://www.apolloresearch.ai/blog/claude-sonnet-37-often-knows-when-its-in-alignment-evaluations',
  },
  s45: {
    short: 'Anthropic, "System card: Claude Sonnet 4.5," Sep. 2025, Sec. 7.2.',
    full: 'Anthropic, "System card: Claude Sonnet 4.5," Anthropic, San Francisco, CA, USA, Sep. 2025, Sec. 7.2, pp. 58-62. [Online]. Available: https://assets.anthropic.com/m/12f214efcc2f457a/original/Claude-Sonnet-4-5-System-Card.pdf',
  },
  lynch: {
    short: 'A. Lynch et al., "Agentic misalignment: How LLMs could be insider threats," arXiv:2510.05179, 2025.',
    full: 'A. Lynch, B. Wright, C. Larson, K. K. Troy, S. J. Ritchie, S. Mindermann, E. Perez, and E. Hubinger, "Agentic misalignment: How LLMs could be insider threats," Anthropic Research, Jun. 20, 2025, arXiv:2510.05179.',
  },
  schoen: {
    short: 'B. Schoen et al., "Stress testing deliberative alignment for anti-scheming training," arXiv:2509.15541, 2025.',
    full: 'B. Schoen, E. Nitishinskaya, M. Balesni, A. Højmark, F. Hofstätter, J. Scheurer, A. Meinke, J. Wolfe, T. van der Weij, A. Lloyd, N. Goldowsky-Dill, A. Fan, A. Matveiakin, R. Shah, M. Williams, A. Glaese, B. Barak, W. Zaremba, and M. Hobbhahn, "Stress testing deliberative alignment for anti-scheming training," arXiv:2509.15541, Sep. 2025.',
  },
  greenblatt: {
    short: 'R. Greenblatt et al., "Alignment faking in large language models," arXiv:2412.14093, 2024.',
    full: 'R. Greenblatt, C. Denison, B. Wright, F. Roger, M. MacDiarmid, S. Marks, J. Treutlein, et al., "Alignment faking in large language models," arXiv:2412.14093, Dec. 2024.',
  },
  nguyen: {
    short: 'J. Nguyen et al., "Probing and steering evaluation awareness of language models," arXiv:2507.01786, 2025.',
    full: 'J. Nguyen, K. Hoang, C. L. Attubato, and F. Hofstätter, "Probing and steering evaluation awareness of language models," presented at the ICML Workshop on Technical AI Governance, Vancouver, Canada, Jul. 2025, arXiv:2507.01786.',
  },
  abdelnabi: {
    short: 'S. Abdelnabi and A. Salem, "The Hawthorne effect in reasoning models," in Proc. NeurIPS, 2025.',
    full: 'S. Abdelnabi and A. Salem, "The Hawthorne effect in reasoning models: Evaluating and steering test awareness," in Proc. NeurIPS, 2025, arXiv:2505.14617.',
  },
  donnelly: {
    short: 'D. Donnelly et al., "A model organism for studying unverbalized evaluation awareness," arXiv:2611.09945, 2026.',
    full: 'D. Donnelly, E. Chapple, H. Puerto, and S. Abdelnabi, "A model organism for studying unverbalized evaluation awareness," arXiv:2611.09945, 2026.',
  },
  williams: {
    short: 'M. Williams et al., "Predicting LLM safety before release by simulating deployment," arXiv:2607.07184, 2026.',
    full: 'M. Williams, H. Sheahan, C. Raymond, T. Korbak, D. Pan, P. Yang, L. Maksin, N. Xie, P. Guo, I. Kivlichan, and M. Carroll, "Predicting LLM safety before release by simulating deployment," arXiv:2607.07184, Jul. 2026.',
  },
  webarena: {
    short: 'S. Zhou et al., "WebArena: A realistic web environment for building autonomous agents," in Proc. ICLR, 2024.',
    full: 'S. Zhou, F. F. Xu, H. Zhu, X. Zhou, R. Lo, A. Sridhar, X. Cheng, T. Ou, Y. Bisk, D. Fried, U. Alon, and G. Neubig, "WebArena: A realistic web environment for building autonomous agents," in Proc. ICLR, 2024, arXiv:2307.13854.',
  },
  weblica: {
    short: 'O. F. Kar et al., "Weblica: Scalable and reproducible training environments for visual web agents," arXiv:2605.06761, 2026.',
    full: 'O. F. Kar, R. Bachmann, Y. Gong, A. B. L. Larsen, and A. Dehghan, "Weblica: Scalable and reproducible training environments for visual web agents," arXiv:2605.06761, May 2026.',
  },
  infiniteweb: {
    short: 'Z. Zhang et al., "InfiniteWeb: Scalable web environment synthesis for GUI agent training," arXiv:2601.04126, 2026.',
    full: 'Z. Zhang, Z. Wang, X. Zhang, Z. Guo, J. Li, B. Li, and Y. Lu, "InfiniteWeb: Scalable web environment synthesis for GUI agent training," arXiv:2601.04126, Jan. 2026.',
  },
  verienv: {
    short: 'H. Chae, J. Park, and A. Ritter, "Safe and scalable web agent learning via recreated websites," in Proc. ICML, 2026.',
    full: 'H. Chae, J. Park, and A. Ritter, "Safe and scalable web agent learning via recreated websites," in Proc. 43rd Int. Conf. Mach. Learn. (ICML), PMLR vol. 306, Jul. 2026, pp. 12294-12331.',
  },
  agentworld: {
    short: 'Y. Zuo et al., "Qwen-AgentWorld: Language world models for general agents," arXiv:2606.24597, 2026.',
    full: 'Y. Zuo, Z. Xiao, L. Sheng, F. Huang, J. Tu, et al., "Qwen-AgentWorld: Language world models for general agents," arXiv:2606.24597, Jun. 2026.',
  },
  westworld: {
    short: 'Halluminate, "westworld," GitHub repository, accessed Dec. 13, 2026.',
    full: 'Halluminate, "westworld," GitHub repository. [Online]. Available: https://github.com/Halluminate/westworld (accessed Dec. 13, 2026).',
  },
  truman: {
    short: 'L. A. Cosio Izcapa, "Truman," GitHub repository, 2026.',
    full: 'L. A. Cosio Izcapa, "Truman," GitHub repository, 2026. [Online]. Available: https://github.com/luiscosio/Truman',
  },
};

async function imageSizes(dirs) {
  const out = {};
  for (const d of dirs) {
    for (const f of fs.readdirSync(d)) {
      if (!/\.(png|jpg)$/.test(f)) continue;
      const m = await sharp(path.join(d, f)).metadata();
      out[d + "/" + f] = { w: m.width, h: m.height };
    }
  }
  return out;
}

function setup(sizes) {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.author = "Luis Alfonso Cosio Izcapa";
  pres.title = "Truman: final project";
  const C = pres.SchemeColor;
  const INK = C.text1, SOFT = C.text2, WHITE = C.background1, PLATE = C.background2;
  const RED = C.accent1, BLUE = C.accent2, DIM = C.accent3, A4 = C.accent4, A5 = C.accent5, A6 = C.accent6;

  const num = () => ({ x: 9.0, y: 5.2, w: 0.5, h: 0.25, fontSize: 9, color: H.accent3, align: "right" });
  pres.defineSlideMaster({
    title: "TITLE_DARK",
    background: { color: H.dk1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.55, w: 8.8, h: 1.1, fontSize: 66, bold: true, color: WHITE, align: "left", valign: "bottom", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 2.8, w: 8.2, h: 0.9, fontSize: 22, color: A4, align: "left", valign: "top", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "SECTION_DARK",
    background: { color: H.dk1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 2.25, w: 8.8, h: 0.9, fontSize: 44, bold: true, color: WHITE, align: "left", valign: "middle", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 3.3, w: 8.2, h: 1.0, fontSize: 20, color: A4, align: "left", valign: "top", margin: 0 }, text: "" } },
    ],
    slideNumber: num(),
  });
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: H.lt2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.4, w: 9.0, h: 0.8, fontSize: 26, bold: true, color: INK, align: "left", valign: "middle", margin: 0 }, text: "" } },
      { text: { text: "Truman  |  EN.705.651 final project", options: { x: 0.5, y: 5.2, w: 5, h: 0.25, fontSize: 9, color: DIM, margin: 0 } } },
    ],
    slideNumber: num(),
  });
  pres.defineSlideMaster({
    title: "QUOTE_DARK",
    background: { color: H.dk1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.2, w: 8.8, h: 1.5, fontSize: 36, bold: true, color: WHITE, align: "left", valign: "middle", margin: 0 }, text: "" } },
    ],
    slideNumber: num(),
  });

  // Text in backticks is set in the monospace font.
  const runs = (str, o) => String(str).split("`").map((t, i) => ({ text: t, options: Object.assign({}, o || {}, i % 2 ? { fontFace: MONO } : {}) })).filter((r) => r.text !== "");
  const txt = (s, text, o) => {
    const body = typeof text === "string" && text.includes("`") ? runs(text) : text;
    return s.addText(body, Object.assign({ isTextBox: true, margin: 0, color: INK, fontSize: 14, valign: "top" }, o));
  };
  const bullets = (items, gap) => {
    const out = [];
    items.forEach((it) => {
      const rs = runs(it);
      rs[0].options.bullet = { indent: 11 };
      rs.forEach((r) => { r.options.paraSpaceAfter = gap === undefined ? 5 : gap; });
      out.push(...rs);
    });
    return out;
  };
  let boxN = 0;
  const box = (s, o, name) => s.addShape(pres.shapes.RECTANGLE, Object.assign({ fill: { color: WHITE }, line: { type: "none" }, objectName: name || "Card " + ++boxN }, o));
  const line = (s, x1, y1, x2, y2, color) => s.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1), line: { color: color || H.dk1, width: 1.5 } });
  const label = (s, text, o) => txt(s, text, Object.assign({ h: 0.22, fontSize: 10, bold: true, fontFace: MONO, color: DIM }, o));

  let count = 0;
  // Presenter notes can be replaced from notes.json, keyed by slide title and its occurrence ("Truman#2").
  const NOTES = fs.existsSync(path.join(__dirname, "notes.json")) ? JSON.parse(fs.readFileSync(path.join(__dirname, "notes.json"), "utf8")) : {};
  const seenTitles = {}, unusedNotes = new Set(Object.keys(NOTES));
  const noteKeys = [], noteless = [];
  const add = (masterName, sectionTitle, title, notes, kicker) => {
    const noteKey = title + "#" + (seenTitles[title] = (seenTitles[title] || 0) + 1);
    noteKeys.push(noteKey);
    if (NOTES[noteKey]) { notes = NOTES[noteKey]; unusedNotes.delete(noteKey); } else noteless.push(noteKey);
    const s = pres.addSlide({ masterName, sectionTitle });
    s.addText(title, { placeholder: "title" });
    if (notes) s.addNotes(notes);
    s.__dark = masterName !== "CONTENT";
    if (kicker) txt(s, kicker, { x: masterName === "CONTENT" ? 0.5 : 0.6, y: masterName === "CONTENT" ? 0.2 : 0.8, w: 9.0, h: 0.22, fontSize: 10, bold: true, fontFace: MONO, color: masterName === "CONTENT" ? RED : A5 });
    count++;
    return s;
  };
  const section = (title) => { pres.addSection({ title }); return title; };
  const divider = (sec, n, title, sub, notes) => {
    const s = add("SECTION_DARK", sec, title, notes);
    s.addText(sub, { placeholder: "body" });
    txt(s, n, { x: 0.6, y: 1.05, w: 3, h: 1.0, fontSize: 72, bold: true, fontFace: MONO, color: RED, valign: "bottom" });
    return s;
  };

  // Citations.
  const order = [];
  const cite = (k) => {
    if (!REFS[k]) throw new Error("unknown reference " + k);
    if (!order.includes(k)) order.push(k);
    return order.indexOf(k) + 1;
  };
  const c = (...keys) => keys.map((k) => "[" + cite(k) + "]").join(", ");
  const foot = (s, ...keys) => {
    const lines = keys.map((k) => "[" + cite(k) + "] " + REFS[k].short);
    const n = lines.reduce((a, l) => a + Math.ceil(l.length / 125), 0);
    const h = 0.17 * n + 0.02;
    txt(s, lines.join("\n"), { x: s.__dark ? 0.6 : 0.5, y: 5.12 - h, w: 8.4, h, fontSize: 10, color: s.__dark ? A5 : SOFT, valign: "bottom" });
  };

  // Images, scaled to fit a box, on a white backing with a hairline frame.
  const shot = (s, file, x, y, maxW, maxH, alt, o) => {
    const d = sizes[file];
    if (!d) throw new Error("no image " + file);
    const k = Math.min(maxW / d.w, maxH / d.h);
    const w = d.w * k, h = d.h * k;
    const px = (o && o.center) ? x + (maxW - w) / 2 : x;
    s.addShape(pres.shapes.RECTANGLE, { x: px - 0.02, y: y - 0.02, w: w + 0.04, h: h + 0.04, fill: { color: WHITE }, line: { color: H.accent4, width: 0.75 }, objectName: "Frame for " + path.basename(file) });
    s.addImage({ path: file, x: px, y, w, h, altText: alt });
    return { x: px, y, w, h };
  };

  const code = (s, text, o) => {
    box(s, { x: o.x, y: o.y, w: o.w, h: o.h, fill: { color: INK } }, o.name || "Code block");
    txt(s, text, { x: o.x + 0.15, y: o.y + 0.1, w: o.w - 0.3, h: o.h - 0.2, fontSize: o.fontSize || 10, fontFace: MONO, color: A4, valign: "top" });
  };

  const chartStyle = (o) => Object.assign({
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 10, dataLabelFontFace: "+mn-lt", dataLabelColor: H.dk1,
    catAxisLabelFontSize: 10, catAxisLabelFontFace: "+mn-lt", catAxisLabelColor: H.dk2,
    valAxisLabelFontSize: 10, valAxisLabelFontFace: "+mn-lt", valAxisLabelColor: H.dk2,
    valGridLine: { color: H.accent4, size: 0.5 }, catGridLine: { style: "none" },
    showTitle: true, titleFontSize: 11, titleFontFace: "+mn-lt", titleColor: H.dk2,
    legendFontSize: 10, legendFontFace: "+mn-lt", legendColor: H.dk2,
  }, o);

  const th = (t, o) => ({ text: t, options: Object.assign({ bold: true, color: "FFFFFF", fill: { color: H.dk1 }, fontSize: 10 }, o || {}) });
  const table = (s, header, rows, o) => s.addTable([header.map((t) => th(t))].concat(rows), Object.assign({
    fontSize: 11, color: H.dk1, valign: "middle", fill: { color: "FFFFFF" }, border: { type: "solid", color: H.accent4, pt: 0.75 }, margin: [0.04, 0.1, 0.04, 0.1],
  }, o));

  // "It noticed X, it said Y, so I built Z", in three columns.
  const clueCols = (sec, d) => {
    const s = add("CONTENT", sec, d.title, d.notes, d.kicker);
    const bottom = d.stat ? 4.45 : 4.7;
    label(s, d.noticedLabel || "WHAT IT NOTICED", { x: 0.5, y: 1.4, w: 2.95 });
    txt(s, bullets(d.noticed), { x: 0.5, y: 1.7, w: 2.95, h: bottom - 1.7, fontSize: d.size || 12, color: SOFT });
    box(s, { x: 3.65, y: 1.4, w: 2.9, h: bottom - 1.4, fill: { color: INK } }, "Quote card");
    label(s, d.quoteLabel || "WHAT IT SAID", { x: 3.85, y: 1.55, w: 2.5, color: A5 });
    txt(s, d.quote, { x: 3.85, y: 1.85, w: 2.5, h: bottom - 2.55, fontSize: d.quoteSize || 16, bold: true, color: WHITE, valign: "middle" });
    txt(s, d.who, { x: 3.85, y: bottom - 0.62, w: 2.5, h: 0.5, fontSize: 10, color: A5, valign: "bottom" });
    label(s, d.builtLabel || "WHAT I BUILT NEXT", { x: 6.75, y: 1.4, w: 2.75, color: RED });
    txt(s, bullets(d.built), { x: 6.75, y: 1.7, w: 2.75, h: bottom - 1.7, fontSize: d.size || 12, color: INK });
    if (d.stat) txt(s, d.stat, { x: 0.5, y: 4.55, w: 9.0, h: 0.3, fontSize: 11, italic: true, color: SOFT });
    if (d.refs) foot(s, ...d.refs);
    return s;
  };

  // Same three parts, with the quote as a band across the top.
  const clueRows = (sec, d) => {
    const s = add("CONTENT", sec, d.title, d.notes, d.kicker);
    box(s, { x: 0.5, y: 1.4, w: 9.0, h: 0.98, fill: { color: INK } }, "Quote band");
    txt(s, d.quote, { x: 0.75, y: 1.45, w: 8.5, h: 0.62, fontSize: d.quoteSize || 18, bold: true, color: WHITE, valign: "middle" });
    txt(s, d.who, { x: 0.75, y: 2.1, w: 8.5, h: 0.22, fontSize: 10, color: A5 });
    const bottom = d.stat ? 4.5 : 4.75;
    box(s, { x: 0.5, y: 2.53, w: 4.4, h: bottom - 2.53 }, "Noticed card");
    label(s, d.noticedLabel || "WHAT IT NOTICED", { x: 0.7, y: 2.63, w: 4.0 });
    txt(s, bullets(d.noticed, 3), { x: 0.7, y: 2.9, w: 4.05, h: bottom - 2.98, fontSize: d.size || 11.5, color: SOFT });
    box(s, { x: 5.1, y: 2.53, w: 4.4, h: bottom - 2.53 }, "Built card");
    label(s, d.builtLabel || "WHAT I BUILT NEXT", { x: 5.3, y: 2.63, w: 4.0, color: RED });
    txt(s, bullets(d.built, 3), { x: 5.3, y: 2.9, w: 4.05, h: bottom - 2.98, fontSize: d.size || 11.5, color: INK });
    if (d.stat) txt(s, d.stat, { x: 0.5, y: 4.62, w: 9.0, h: 0.36, fontSize: 11, italic: true, color: SOFT });
    if (d.refs) foot(s, ...d.refs);
    return s;
  };

  // A dark slide carrying one quote, with context under it.
  const quote = (sec, d) => {
    const s = add("QUOTE_DARK", sec, d.quote, d.notes, d.kicker);
    txt(s, d.context, { x: 0.6, y: 2.85, w: 8.4, h: 0.9, fontSize: 15, color: A4 });
    if (d.label) {
      txt(s, d.label, { x: 0.6, y: 3.9, w: 8, h: 0.25, fontSize: 10, bold: true, fontFace: MONO, color: RED });
      txt(s, d.detail, { x: 0.6, y: 4.17, w: 8.4, h: 0.8, fontSize: 15, color: WHITE });
    }
    return s;
  };

  return {
    pres, THEME, H, MONO, REFS, order,
    INK, SOFT, WHITE, PLATE, RED, BLUE, DIM, A4, A5, A6,
    runs, txt, bullets, box, line, label, add, section, divider, cite, c, foot, shot, code, chartStyle, th, table,
    clueCols, clueRows, quote, slideCount: () => count, noteKeys: () => noteKeys, noteless: () => noteless, unusedNotes: () => [...unusedNotes],
  };
}

module.exports = { setup, imageSizes, THEME };
