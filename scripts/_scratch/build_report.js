/* 원본 슬라이드 양식(A4 가로, 150dpi) 그대로 재현하고,
   비어 있던 연회색 띠에 요약문 2줄을 채워 넣은 보고서형 덱. */
const fs = require("fs");
const path = require("path");
const PptxGenJS = require("pptxgenjs");

const BASE = __dirname;
const RUN = "/sessions/vibrant-loving-ramanujan/mnt/ClaudeMarketResearchCowork/runs/2026-08";
const OUT = path.join(BASE, "deck", "2026-08_월간주택시장리뷰_보고서.pptx");

const summary = JSON.parse(fs.readFileSync(path.join(RUN, "03_summary/summary.json"), "utf8"));
const parts = JSON.parse(fs.readFileSync(path.join(BASE, "parts.json"), "utf8"));
const ppt = summary.final_report.ppt_summary;
const scripts = summary.final_report.presentation_script;
const topicOf = Object.fromEntries(scripts.map((s) => [s.page, s.topic]));
const scriptOf = Object.fromEntries(scripts.map((s) => [s.page, s.script]));

const DPI = 150;
const px = (v) => v / DPI;

const GRAY_TITLE = "808080";
const GRAY_CAP = "D9D9D9";
const INK = "111111";
const MUTED = "666666";
const KR = "맑은 고딕";

const pres = new PptxGenJS();
// 원본과 동일한 A4 가로 (1753x1240 px @150dpi)
pres.defineLayout({ name: "A4L", width: px(1753), height: px(1240) });
pres.layout = "A4L";
pres.author = "래미안";
pres.title = "2026-08 월간 주택시장 리뷰";

const SW = px(1753);
const SH = px(1240);

ppt.forEach((it) => {
  const p = it.page;
  const g = parts[String(p)];
  const s = pres.addSlide();
  s.background = { color: "FFFFFF" };

  // 1) 상단 머리말 ("월간 주택시장 리뷰 8월호")
  s.addImage({
    path: path.join(BASE, "charts", `p${p}_head.png`),
    x: 0, y: 0, w: px(g.head[2]), h: px(g.head[3]),
  });

  // 2) 제목바 (원본 이미지 그대로 — 글꼴·우측 주석까지 보존)
  s.addImage({
    path: path.join(BASE, "charts", `p${p}_title.png`),
    x: px(g.title[0]), y: px(g.title[1]),
    w: px(g.title[2] - g.title[0]), h: px(g.title[3] - g.title[1]),
  });

  // 3) 요약문 띠 (원본에서 비어 있던 연회색 자리)
  const cx = px(g.cap[0]);
  const cy = px(g.cap[1]);
  const cw = px(g.cap[2] - g.cap[0]);
  const ch = px(g.cap[3] - g.cap[1]);
  s.addShape(pres.ShapeType.rect, {
    x: cx, y: cy, w: cw, h: ch,
    fill: { color: GRAY_CAP }, line: { color: GRAY_CAP, width: 0 },
  });
  s.addText(
    [
      { text: it.line_1, options: { bullet: { code: "25AA" }, breakLine: true } },
      { text: it.line_2, options: { bullet: { code: "25AA" } } },
    ],
    {
      x: cx + 0.13, y: cy + 0.03, w: cw - 0.26, h: ch - 0.06,
      margin: 0, valign: "middle",
      fontFace: KR, fontSize: 11.5, bold: true, color: INK,
      lineSpacingMultiple: 1.16,
    }
  );

  // 4) 차트 (원본 좌표 그대로)
  g.charts.forEach((c) => {
    const [bx0, by0, bx1, by1] = c.box;
    s.addImage({
      path: path.join(BASE, "charts", c.file),
      x: px(bx0), y: px(by0), w: px(bx1 - bx0), h: px(by1 - by0),
    });
  });

  // 5) 하단 쪽번호
  s.addText(`- ${p} -`, {
    x: 0, y: SH - 0.42, w: SW, h: 0.26, margin: 0,
    align: "center", fontFace: KR, fontSize: 10, color: MUTED,
  });

  s.addNotes(scriptOf[p]);
});

pres.writeFile({ fileName: OUT }).then(() => console.log("written:", OUT));
