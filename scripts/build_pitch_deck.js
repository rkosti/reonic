const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(path.resolve(__dirname, "../.agents/skills/pptx/scripts/apply_theme.js"));

const ROOT = path.resolve(__dirname, "..");
const OUT_FILE = path.join(ROOT, "Reonic_Site_Visit_Copilot_Pitch.pptx");

const THEME = {
  name: "Reonic Field Blueprint",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "0F2230", // Deep Prussian slate
    lt1: "FFFFFF", // Crisp white
    dk2: "1E3A52", // Steel navy
    lt2: "F3F6F8", // Daylight blueprint slate
    accent1: "2E7D32", // Clean-energy leaf green
    accent2: "1D4ED8", // Technical cobalt
    accent3: "B42318", // Blocker crimson
    accent4: "B54708", // Warning amber
    accent5: "425889", // Reonic heat-pump blue
    accent6: "4A6070", // Muted slate
    hlink: "1D4ED8",
    folHlink: "425889",
  },
};

async function buildDeck() {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9"; // 10" x 5.625"
  pres.author = "Reonic Site Visit Copilot Team";
  pres.company = "Big Berlin Hack 2026";
  pres.title = "Reonic Site Visit Copilot";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };

  const C = pres.SchemeColor;

  // Dark layout for opening & closing slides ("sandwich" contrast)
  pres.defineSlideMaster({
    title: "DARK_HERO",
    background: { color: C.text1 },
    margin: [0.5, 0.6, 0.5, 0.6],
    objects: [
      {
        text: {
          text: "Reonic Track  |  Big Berlin Hack 2026",
          options: { x: 0.6, y: 5.15, w: 6.0, h: 0.3, fontSize: 10, color: C.background2, margin: 0 },
        },
      },
    ],
    slideNumber: { x: 9.0, y: 5.15, w: 0.4, h: 0.3, fontSize: 10, color: C.background2 },
  });

  // Light content layout with consistent header placeholder & footer
  pres.defineSlideMaster({
    title: "LIGHT_CONTENT",
    background: { color: C.background1 },
    margin: [0.5, 0.6, 0.55, 0.6],
    objects: [
      {
        placeholder: {
          options: {
            name: "title",
            type: "title",
            x: 0.6,
            y: 0.38,
            w: 8.8,
            h: 0.65,
            fontSize: 28,
            bold: true,
            color: C.text1,
            align: "left",
            valign: "top",
            margin: 0,
          },
          text: "Slide Title",
        },
      },
      {
        text: {
          text: "Reonic Site Visit Copilot",
          options: { x: 0.6, y: 5.18, w: 4.5, h: 0.28, fontSize: 10, color: C.accent6, margin: 0 },
        },
      },
    ],
    slideNumber: { x: 9.0, y: 5.18, w: 0.4, h: 0.28, fontSize: 10, color: C.accent6 },
  });

  // =========================================================================
  // SECTION 1: PROBLEM & SOLUTION
  // =========================================================================
  pres.addSection({ title: "Problem and Solution" });

  // SLIDE 1: Dark Hero with real site-visit imagery
  const s1 = pres.addSlide({ masterName: "DARK_HERO", sectionTitle: "Problem and Solution" });
  s1.addText("Reonic Site Visit Copilot", {
    x: 0.6, y: 0.85, w: 5.4, h: 1.2,
    fontSize: 40, bold: true, color: C.background1, margin: 0, isTextBox: true,
  });
  s1.addText("Turn unsorted basement photos and 30-minute home conversations into evidence-backed h360Offer checklists — flagging conflicts and €3,500+ blockers before installation day.", {
    x: 0.6, y: 2.25, w: 5.2, h: 1.35,
    fontSize: 15, color: C.background2, margin: 0, isTextBox: true,
  });
  s1.addShape(pres.ShapeType.roundRect, {
    x: 0.6, y: 3.85, w: 5.0, h: 0.85, rectRadius: 0.08,
    fill: { color: C.text2 }, line: { color: C.accent5, pt: 1 },
  });
  s1.addText("Zero checklist re-authoring: runs natively on any installer's Reonic checklist.types.ts JSON.", {
    x: 0.8, y: 4.02, w: 4.6, h: 0.55,
    fontSize: 13, italic: true, color: C.background1, margin: 0, isTextBox: true,
  });
  s1.addImage({
    path: path.join(ROOT, "Images/Gemini_Generated_Image_1l7ird1l7ird1l7i.jpeg"),
    x: 6.15, y: 0.7, w: 3.25, h: 2.05, sizing: { type: "cover", w: 3.25, h: 2.05 },
  });
  s1.addImage({
    path: path.join(ROOT, "Images/Gemini_Generated_Image_j2dsl7j2dsl7j2ds.jpeg"),
    x: 6.15, y: 2.95, w: 3.25, h: 2.0, sizing: { type: "cover", w: 3.25, h: 2.0 },
  });
  s1.addNotes("Open with the real stakes: an old Diazed screw-fuse cabinet or an Eternit asbestos roof missed during a visit costs thousands on installation day.");

  // SLIDE 2: Why Manual Checklists Break Installer Scaling
  const s2 = pres.addSlide({ masterName: "LIGHT_CONTENT", sectionTitle: "Problem and Solution" });
  s2.addText("Missed site details turn into second visits and installation-day surprises", { placeholder: "title" });

  const statCards = [
    { x: 0.6, num: "35 min", lbl: "Manual post-visit admin", desc: "Sorting 30+ phone & drone photos into multi-part Reonic slots and re-listening to notes." },
    { x: 3.65, num: "€3,500+", lbl: "Unplanned VDE / roof blockers", desc: "Screw-fuse cabinets, Eternit asbestos roofs, R290 window zones, or 2.02 m cellar ceilings." },
    { x: 6.7, num: "2 sources", lbl: "Photos vs. homeowner memory", desc: "Homeowners say 'under-sink heater' or 'not listed' when the basement or facade proves otherwise." },
  ];
  statCards.forEach((c) => {
    s2.addShape(pres.ShapeType.roundRect, {
      x: c.x, y: 1.3, w: 2.75, h: 2.35, rectRadius: 0.08,
      fill: { color: C.background2 }, line: { color: "D5DEE6", pt: 1 },
    });
    s2.addText(c.num, {
      x: c.x + 0.2, y: 1.48, w: 2.35, h: 0.65,
      fontSize: 32, bold: true, color: C.accent3, margin: 0, isTextBox: true,
    });
    s2.addText(c.lbl, {
      x: c.x + 0.2, y: 2.18, w: 2.35, h: 0.35,
      fontSize: 14, bold: true, color: C.text1, margin: 0, isTextBox: true,
    });
    s2.addText(c.desc, {
      x: c.x + 0.2, y: 2.58, w: 2.35, h: 0.95,
      fontSize: 12, color: C.accent6, margin: 0, isTextBox: true,
    });
  });

  s2.addShape(pres.ShapeType.roundRect, {
    x: 0.6, y: 3.95, w: 8.85, h: 0.95, rectRadius: 0.08,
    fill: { color: C.text1 },
  });
  s2.addText("Our rule: Models extract observations; deterministic Python reconciles answers, flags hazards, and never invents missing data.", {
    x: 0.85, y: 4.18, w: 8.35, h: 0.5,
    fontSize: 15, bold: true, color: C.background1, margin: 0, isTextBox: true,
  });
  s2.addNotes("Highlight installer capacity as the bottleneck of the energy transition and why deterministic abstention prevents hallucinated offers.");

  // =========================================================================
  // SECTION 2: ARCHITECTURE & PRODUCT FIT
  // =========================================================================
  pres.addSection({ title: "Architecture and Product Fit" });

  // SLIDE 3: 4-Stage Pipeline
  const s3 = pres.addSlide({ masterName: "LIGHT_CONTENT", sectionTitle: "Architecture and Product Fit" });
  s3.addText("Four-stage architecture: multimodal extraction + 0 ms deterministic rules", { placeholder: "title" });

  const stages = [
    { x: 0.6, step: "Stage 1: Vision", sub: "Gemini 4 Hydrogen", body: "Parallel per-photo analysis with SHA-256 cache. Maps ImageParts, checks glare/blur/fingers, and flags visual hazards." },
    { x: 2.88, step: "Stage 2: Speech & Text", sub: "Gemini 4 + Gradium STT", body: "Processes Reonic transcripts, van voice notes, and follow-up emails. Resolves intra-call self-corrections." },
    { x: 5.16, step: "Stage 3: Reconcile", sub: "Pure Python (rules.py)", body: "Evaluates ConditionalAction chains, pre-fills conflicts by field precedence, and auto-ticks Photo Quality boxes." },
    { x: 7.44, step: "Stage 4: Flags & Gate", sub: "Tavily + Vonage + OTLP", body: "10 deterministic rules + open OOD blocker slot, Tavily citations, Vonage SMS follow-up, ClickStack traces." },
  ];
  stages.forEach((st) => {
    s3.addShape(pres.ShapeType.roundRect, {
      x: st.x, y: 1.3, w: 2.02, h: 2.65, rectRadius: 0.08,
      fill: { color: C.background2 }, line: { color: "CBD5E1", pt: 1 },
    });
    s3.addText(st.step, {
      x: st.x + 0.15, y: 1.45, w: 1.72, h: 0.35,
      fontSize: 14, bold: true, color: C.text1, margin: 0, isTextBox: true,
    });
    s3.addText(st.sub, {
      x: st.x + 0.15, y: 1.82, w: 1.72, h: 0.3,
      fontSize: 11, italic: true, color: C.accent2, margin: 0, isTextBox: true,
    });
    s3.addText(st.body, {
      x: st.x + 0.15, y: 2.2, w: 1.72, h: 1.6,
      fontSize: 11.5, color: C.accent6, margin: 0, isTextBox: true,
    });
  });

  s3.addShape(pres.ShapeType.roundRect, {
    x: 0.6, y: 4.2, w: 8.85, h: 0.72, rectRadius: 0.06,
    fill: { color: "ECFDF3" }, line: { color: "ABEFC6", pt: 1 },
  });
  s3.addText("Because Stages 3 and 4 are pure Python, human field overrides and 1-click conflict resolutions update the export gate in 0 ms.", {
    x: 0.8, y: 4.38, w: 8.45, h: 0.36,
    fontSize: 13, bold: true, color: C.accent1, margin: 0, isTextBox: true,
  });
  s3.addNotes("Explain why separating extraction from decision logic beats one giant prompt on reliability, testability, and UI speed.");

  // SLIDE 4: Built for How Consultants and Planners Actually Work
  const s4 = pres.addSlide({ masterName: "LIGHT_CONTENT", sectionTitle: "Architecture and Product Fit" });
  s4.addText("Built around real details from Reonic's transcripts and h360Offer schema", { placeholder: "title" });

  const features = [
    { y: 1.3, title: "Camera Roll vs. Homeowner SMS Triage", desc: "Detects when a consultant says 'Let me photograph the nameplate' (@ 09:11) vs. never visiting it — telling planners to check the phone/drone SD card before texting the customer." },
    { y: 2.38, title: "Intra-Conversation Self-Corrections", desc: "Handles evolving 30-min visits ('ASAP' at 0:55 becoming 'In 4-6 months' at 26:50; forgotten 800 W balcony solar; second active attic meter) without false conflict noise." },
    { y: 3.46, title: "1-Click Conflict Cards & Auto Photo-Quality Check", desc: "Shows basement photo vs. spoken quote side-by-side, and automatically ticks/unticks Reonic's 4 Photo Quality Checkboxes when glare or fingers block a shot." },
  ];
  features.forEach((f) => {
    s4.addShape(pres.ShapeType.roundRect, {
      x: 0.6, y: f.y, w: 5.55, h: 0.92, rectRadius: 0.06,
      fill: { color: C.background2 }, line: { color: "D5DEE6", pt: 1 },
    });
    s4.addText(f.title, {
      x: 0.8, y: f.y + 0.1, w: 5.15, h: 0.28,
      fontSize: 14, bold: true, color: C.text1, margin: 0, isTextBox: true,
    });
    s4.addText(f.desc, {
      x: 0.8, y: f.y + 0.4, w: 5.15, h: 0.46,
      fontSize: 11.5, color: C.accent6, margin: 0, isTextBox: true,
    });
  });

  s4.addImage({
    path: path.join(ROOT, "data/generated_images/edge_01_hot_water_tank_300l.jpg"),
    x: 6.4, y: 1.3, w: 3.05, h: 1.95, sizing: { type: "cover", w: 3.05, h: 1.95 },
  });
  s4.addImage({
    path: path.join(ROOT, "Images/Gemini_Generated_Image_dojgfxdojgfxdojg.jpeg"),
    x: 6.4, y: 3.4, w: 3.05, h: 1.5, sizing: { type: "cover", w: 3.05, h: 1.5 },
  });
  s4.addNotes("Point to the 300L tank conflict and the flash-glare eBZ meter photo where our copilot refuses to guess the unreadable meter reading.");

  // =========================================================================
  // SECTION 3: EVALUATION & IMPACT
  // =========================================================================
  pres.addSection({ title: "Evaluation and Impact" });

  // SLIDE 5: Blueprint Benchmark + Unseen OOD Holdout Chart
  const s5 = pres.addSlide({ masterName: "LIGHT_CONTENT", sectionTitle: "Evaluation and Impact" });
  s5.addText("Tested on deterministic blueprints + 2 unseen out-of-distribution traps", { placeholder: "title" });

  s5.addChart(
    pres.ChartType.col,
    [
      { name: "Dev Split (n=5)", labels: ["Field Acc", "Photo F1", "Conflict Recall", "Hazard Recall", "Abstention"], values: [98.3, 93.3, 100, 100, 100] },
      { name: "Untouched Holdout + OOD (n=3)", labels: ["Field Acc", "Photo F1", "Conflict Recall", "Hazard Recall", "Abstention"], values: [100, 100, 100, 100, 100] },
    ],
    {
      x: 0.55, y: 1.25, w: 5.45, h: 3.65,
      barGrouping: "clustered",
      chartColors: [THEME.colors.dk1, THEME.colors.accent1],
      showTitle: true,
      title: "Benchmark Scores (%)",
      titleFontFace: "+mj-lt",
      titleFontSize: 13,
      titleColor: THEME.colors.dk1,
      showLegend: true,
      legendPos: "b",
      legendFontFace: "+mn-lt",
      legendFontSize: 10,
      showValue: true,
      dataLabelPosition: "outEnd",
      dataLabelFontSize: 9,
      dataLabelColor: THEME.colors.dk1,
      dataLabelFontFace: "+mn-lt",
      valAxisMinVal: 0,
      valAxisMaxVal: 112,
      valAxisLabelFontFace: "+mn-lt",
      valAxisLabelFontSize: 10,
      valAxisLabelColor: THEME.colors.accent6,
      catAxisLabelFontFace: "+mn-lt",
      catAxisLabelFontSize: 10,
      catAxisLabelColor: THEME.colors.dk1,
      valGridLine: { color: "E2E8F0", size: 0.75 },
      catGridLine: { style: "none" },
    }
  );

  s5.addText("Zero-Leakage OOD Stress Test (Nano Banana Pro)", {
    x: 6.25, y: 1.28, w: 3.2, h: 0.35,
    fontSize: 13.5, bold: true, color: C.text1, margin: 0, isTextBox: true,
  });
  s5.addImage({
    path: path.join(ROOT, "data/generated_images/edge_05_ood_denkmalschutz_slate_roof.jpg"),
    x: 6.25, y: 1.68, w: 1.52, h: 1.2, sizing: { type: "cover", w: 1.52, h: 1.2 },
  });
  s5.addImage({
    path: path.join(ROOT, "data/generated_images/edge_06_ood_fernwaerme_station.jpg"),
    x: 7.92, y: 1.68, w: 1.52, h: 1.2, sizing: { type: "cover", w: 1.52, h: 1.2 },
  });
  s5.addText([
    { text: "Holdout OOD 1: Homeowner denies heritage rules; facade reveals DENKMALSCHUTZ plaque + slate roof -> caught!", options: { bullet: true, breakLine: true } },
    { text: "Holdout OOD 2: Homeowner says 'old gas boiler'; cellar shows municipal Fernwärme substation + <2 m patio -> caught!", options: { bullet: true, breakLine: true } },
    { text: "Known limit: Street-distance Pantile vs. Frankfurt pan ambiguity without close-up tile shot (dev_05).", options: { bullet: true } },
  ], {
    x: 6.25, y: 3.02, w: 3.2, h: 1.9,
    fontSize: 11, color: C.accent6, paraSpaceAfter: 6, margin: 0, isTextBox: true,
  });
  s5.addNotes("Emphasize blueprint-first ground truth, zero prompt mentions of Denkmalschutz or Fernwärme, and honest reporting of dev_05 distant tile confusion.");

  // SLIDE 6: Dark Closing — Business Value & Live Demo
  const s6 = pres.addSlide({ masterName: "DARK_HERO", sectionTitle: "Evaluation and Impact" });
  s6.addText("More megawatts installed per consultant — fewer surprises on installation day", {
    x: 0.6, y: 0.65, w: 8.8, h: 0.95,
    fontSize: 30, bold: true, color: C.background1, margin: 0, isTextBox: true,
  });

  const impacts = [
    { x: 0.6, big: "35 -> 3 min", title: "Exception-only review", body: "Planners filter straight to conflicts, missing required slots, and high-priority blockers." },
    { x: 3.65, big: "Zero guesswork", title: "Every answer grounded", body: "Clickable photo inspection and exact timestamped quotes build immediate planner trust." },
    { x: 6.7, big: "Drop-in ready", title: "Native Reonic schema", body: "Reads unmodified h360Offer JSONs, ConditionalActions, and recorded meeting transcripts." },
  ];
  impacts.forEach((im) => {
    s6.addShape(pres.ShapeType.roundRect, {
      x: im.x, y: 1.85, w: 2.75, h: 2.15, rectRadius: 0.08,
      fill: { color: C.text2 }, line: { color: C.accent5, pt: 1 },
    });
    s6.addText(im.big, {
      x: im.x + 0.2, y: 2.05, w: 2.35, h: 0.5,
      fontSize: 24, bold: true, color: C.background1, margin: 0, isTextBox: true,
    });
    s6.addText(im.title, {
      x: im.x + 0.2, y: 2.62, w: 2.35, h: 0.32,
      fontSize: 14, bold: true, color: C.background2, margin: 0, isTextBox: true,
    });
    s6.addText(im.body, {
      x: im.x + 0.2, y: 3.0, w: 2.35, h: 0.85,
      fontSize: 12, color: C.background2, margin: 0, isTextBox: true,
    });
  });

  s6.addText("Live 5-Minute Demo: Asbestos + Tank Conflict -> 1-Click Resolve -> Camera-Roll Triage -> Export Ready", {
    x: 0.6, y: 4.35, w: 8.8, h: 0.5,
    fontSize: 14, italic: true, color: C.background1, margin: 0, isTextBox: true,
  });
  s6.addNotes("Transition directly into the live localhost:8000 demo.");

  await pres.writeFile({ fileName: OUT_FILE });
  await applyTheme(OUT_FILE, THEME);
  console.log("Built structured deck:", OUT_FILE);
}

buildDeck().catch((err) => {
  console.error(err);
  process.exit(1);
});
