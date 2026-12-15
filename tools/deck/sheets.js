// Contact sheets of rendered slides: 6 per sheet, labelled.
const sharp = require("sharp"); const fs = require("fs");
(async () => {
  const dir = process.argv[2] || "render";
  const only = process.argv[3] ? process.argv[3].split(",").map(Number) : null;
  const files = fs.readdirSync(dir).filter((f) => /^s-\d+\.jpg$/.test(f)).sort();
  const pick = only ? files.filter((f) => only.includes(parseInt(f.slice(2)))) : files;
  for (const f of fs.readdirSync(dir)) if (/^sheet/.test(f)) fs.unlinkSync(dir + "/" + f);
  const W = 800, Hh = 450, per = 6;
  for (let i = 0; i < pick.length; i += per) {
    const part = pick.slice(i, i + per), tiles = [];
    for (let j = 0; j < part.length; j++) {
      const n = parseInt(part[j].slice(2));
      const img = await sharp(dir + "/" + part[j]).resize(W, Hh).toBuffer();
      const lab = Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="60" height="26"><rect width="60" height="26" fill="#000"/><text x="30" y="19" font-size="17" font-family="Arial" fill="#fff" text-anchor="middle">${n}</text></svg>`);
      const x = (j % 2) * (W + 8), y = Math.floor(j / 2) * (Hh + 8);
      tiles.push({ input: img, left: x, top: y }, { input: lab, left: x + W - 62, top: y + 2 });
    }
    await sharp({ create: { width: 2 * W + 8, height: 3 * Hh + 16, channels: 3, background: "#777777" } }).composite(tiles).jpeg({ quality: 82 }).toFile(`${dir}/sheet-${String(i / per + 1).padStart(2, "0")}.jpg`);
  }
  console.log("sheets:", Math.ceil(pick.length / per));
})();
