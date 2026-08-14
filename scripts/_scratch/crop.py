"""원본 슬라이드 PNG(150dpi, A4 가로)에서 상단 머리말·제목바·차트 패널을 잘라낸다.
결과 좌표(px)를 parts.json 에 기록한다. 좌표/150 = 인치 이므로 원본과 동일한 위치에 배치할 수 있다.
"""
from PIL import Image
import numpy as np, json, os

SRC = "deck/img"
OUT = "charts"
os.makedirs(OUT, exist_ok=True)
smap = json.load(open("/sessions/vibrant-loving-ramanujan/mnt/ClaudeMarketResearchCowork/runs/2026-08/slide_map.json"))
pages = {p["page"]: p for p in smap["pages"]}


def spans(mask, minlen):
    out, s = [], None
    for i, x in enumerate(mask):
        if x:
            if s is None:
                s = i
        else:
            if s is not None and i - s >= minlen:
                out.append((s, i))
            s = None
    if s is not None and len(mask) - s >= minlen:
        out.append((s, len(mask)))
    return out


parts = {}
for pg in sorted(pages):
    src = f"{SRC}/housing_data_Page{pg}.png"
    im = Image.open(src).convert("RGB")
    a = np.array(im)
    g = np.array(im.convert("L"))
    H, W = g.shape

    col = a[:, 400, :].astype(int)
    is217 = np.all(np.abs(col - 217) <= 3, 1)
    cap = spans(is217, 10)[0]          # 요약문 자리 (연회색 띠)
    title = (114, cap[0])              # 제목바 (진회색 띠)

    colmask = (g < 250).any(0)
    xs = np.where(colmask)[0]
    x0, x1 = int(xs.min()), int(xs.max()) + 1

    ytop = cap[1] + 2
    rowmask = (g[:, x0:x1] < 250).any(1)
    rb = [b for b in spans(rowmask, 3) if b[0] >= ytop]
    footer = rb[-1] if rb and (rb[-1][1] - rb[-1][0]) < 40 else None
    ybot = footer[0] - 8 if footer else rb[-1][1]

    sub = g[ytop:ybot, :]
    # 차트 제목 글줄(얇은 띠)이 패널 박스와 분리돼 있으므로, 가까운 띠는 하나로 합친다
    raw = spans((sub < 250).any(1), 4)
    merged = []
    for b in raw:
        if merged and b[0] - merged[-1][1] <= 6:
            merged[-1] = (merged[-1][0], b[1])
        else:
            merged.append(b)
    rws = [(r0 + ytop, r1 + ytop) for r0, r1 in merged if r1 - r0 >= 100]
    cls = spans((sub < 250).any(0), 60)

    cells = []
    for ry0, ry1 in rws:
        for cx0, cx1 in cls:
            cells.append([cx0, ry0, cx1, ry1])
    assert len(cells) == len(pages[pg]["charts"]), (pg, len(cells))

    # --- 잘라내기 (여백 6px 추가, 경계 잘림 방지) ---
    PAD = 6
    im.crop((0, 0, W, title[0])).save(f"{OUT}/p{pg}_head.png")
    im.crop((x0, title[0], x1, title[1])).save(f"{OUT}/p{pg}_title.png")
    chart_files = []
    for i, (cx0, cy0, cx1, cy1) in enumerate(cells, 1):
        bx = (max(0, cx0 - PAD), max(0, cy0 - PAD), min(W, cx1 + PAD), min(H, cy1 + PAD))
        f = f"{OUT}/p{pg}_c{i}.png"
        im.crop(bx).save(f)
        chart_files.append({"file": os.path.basename(f), "box": list(bx),
                            "title": pages[pg]["charts"][i - 1]["title"],
                            "position": pages[pg]["charts"][i - 1]["position"]})

    parts[str(pg)] = {
        "W": W, "H": H,
        "head": [0, 0, W, title[0]],
        "title": [x0, title[0], x1, title[1]],
        "cap": [x0, cap[0], x1, cap[1]],
        "footer": list(footer) if footer else None,
        "ncols": len(cls), "nrows": len(rws),
        "charts": chart_files,
    }
    print(f"page {pg:>2}  charts={len(cells)}  grid={len(rws)}x{len(cls)}")

json.dump(parts, open("parts.json", "w"), ensure_ascii=False, indent=1)
print("saved parts.json")
