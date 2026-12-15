// Builds the Truman final-project deck. Palette and wording follow the repo's explainer video.
const path = require("path");
const { setup, imageSizes, THEME } = require("./lib.js");
const { writeTheme, onePPrPerParagraph } = require("./post.js");

const OUT = process.argv[2] || "truman-deck.pptx";

async function main() {
  const K = setup(await imageSizes(["img", "frames"]));
  K.nextSection = (N) => require("./slides4.js")(K, N);
  require("./slides1.js")(K);
  require("./slides2.js")(K);
  require("./slides3.js")(K);
  await K.pres.writeFile({ fileName: OUT });
  await writeTheme(OUT, THEME);
  const fixed = await onePPrPerParagraph(OUT);
  console.log("dropped", fixed, "repeated paragraph property blocks");
  require("fs").writeFileSync(path.join(__dirname, "titles.json"), JSON.stringify(K.noteKeys(), null, 1));
  console.log("slides without a notes entry:", K.noteless().length, "| notes entries not used:", JSON.stringify(K.unusedNotes()));
  console.log("wrote", OUT, K.slideCount(), "slides,", K.order.length, "references");
}
main().catch((e) => { console.error(e); process.exit(1); });
