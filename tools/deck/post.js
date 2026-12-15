// Fixes applied to the file pptxgenjs writes, before anyone opens it.
const fs = require("fs");
const JSZip = require("jszip");

const SLOTS = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"];

// pptxgenjs sets the theme's fonts but leaves Office's colors in ppt/theme/theme1.xml, so every
// scheme color on a slide would resolve to Office blue and orange. Write the deck's own palette
// and name there. Also turns <c:crossesAt val="autoZero"/> into <c:crosses>, which is where that
// word is valid, and drops the ZIP's folder entries.
async function writeTheme(file, theme) {
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  const part = "ppt/theme/theme1.xml";
  for (const slot of SLOTS) {
    if (!/^[0-9A-Fa-f]{6}$/.test(String(theme.colors[slot]))) throw new Error(`theme color ${slot} must be six hex digits`);
  }
  const name = String(theme.name).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const scheme = `<a:clrScheme name="${name}">` +
    SLOTS.map((slot) => `<a:${slot}><a:srgbClr val="${theme.colors[slot].toUpperCase()}"/></a:${slot}>`).join("") + "</a:clrScheme>";
  const xml = (await zip.file(part).async("string"))
    .replace(/<a:clrScheme\b[\s\S]*?<\/a:clrScheme>/, () => scheme)
    .replace(/(<a:(?:theme|fontScheme)\b[^>]*?\bname=")[^"]*"/g, (_, head) => `${head}${name}"`);
  if (!xml.includes(scheme)) throw new Error(`${part} has no color scheme to replace`);
  zip.file(part, xml);
  for (const entry of Object.keys(zip.files)) {
    if (zip.files[entry].dir) { delete zip.files[entry]; continue; }
    if (!entry.endsWith(".xml")) continue;
    const body = await zip.file(entry).async("string");
    const bad = body.match(/<a:srgbClr val="((?![0-9A-Fa-f]{6}")[^"]*)"/);
    if (bad) throw new Error(`${entry} has a color "${bad[1]}" that is not six hex digits`);
    if (body.includes('<c:crossesAt val="autoZero"/>')) zip.file(entry, body.replaceAll('<c:crossesAt val="autoZero"/>', '<c:crosses val="autoZero"/>'));
  }
  fs.writeFileSync(file, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

// pptxgenjs writes one <a:pPr> per run. A paragraph may carry only one, before its first run:
// keep the first and drop the rest.
async function onePPrPerParagraph(file) {
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  let fixed = 0;
  for (const name of Object.keys(zip.files)) {
    if (!/^ppt\/(slides|notesSlides)\/[^/]+\.xml$/.test(name)) continue;
    const xml = await zip.file(name).async("string");
    const out = xml.replace(/<a:p>[\s\S]*?<\/a:p>/g, (p) => {
      let seen = false;
      return p.replace(/<a:pPr\b[^>]*?(?:\/>|>[\s\S]*?<\/a:pPr>)/g, (m) => {
        if (!seen) { seen = true; return m; }
        fixed++;
        return "";
      });
    });
    if (out !== xml) zip.file(name, out, { createFolders: false });
  }
  fs.writeFileSync(file, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  return fixed;
}
module.exports = { writeTheme, onePPrPerParagraph };
