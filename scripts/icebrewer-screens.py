"""Icebrewer 소개 글의 화면과 실행 애니메이션을 다시 만든다.

    uv venv --offline --python 3.12 /tmp/ib-shots/venv
    uv pip install --offline --python /tmp/ib-shots/venv/bin/python \
        <icebrewer wheel> playwright pillow numpy
    /tmp/ib-shots/venv/bin/python scripts/icebrewer-screens.py

설치한 Google Chrome을 쓴다. 예제 프로젝트는 /tmp/dobby-shop과
/tmp/dobby-pipeline에 새로 만든다. --only stills 또는 --only animation으로
한쪽만 만들 수 있다. 애니메이션은 실제 실행을 실제 속도로 담고, Playwright에
들어 있는 ffmpeg로 인코딩한다. 실행이 너무 짧거나 길면 --rows로 맞춘다.
날짜는 오늘을 따라가므로 화면의 "어제"는 찍은 날의 어제다.
"""

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageChops, ImageDraw
from playwright.sync_api import sync_playwright

BLOG = Path(__file__).resolve().parents[1]
OUT = BLOG / "src/content/posts/images/icebrewer"
PROJECT = Path("/tmp/dobby-shop")
MARK = PROJECT / ".made-by-icebrewer-screens"
ICEBREWER = str(Path(sys.executable).parent / "icebrewer")
ZONE = "Asia/Seoul"
TODAY = datetime.now(ZoneInfo(ZONE)).date()
YESTERDAY = TODAY - timedelta(1)
WIDTH, HEIGHT = 1200, 760

JOB = f"""name: Dobby 매출
run_date: {{days_ago: 1, timezone: {ZONE}}}
collect:
  orders: orders/{{run_date}}.csv
transform:
  paid:
    title: 결제된 주문
    from: orders
    filter: status = 'paid'
  by_item:
    title: 상품별 합계
    from: paid
    group_by: {{order_date: order_date, item: item}}
    metrics: {{orders: count(*), amount: sum(amount)}}
serve:
  dobby.daily_sales:
    from: by_item
    mode: replace_date
    date_column: order_date
"""


def environment(project=PROJECT):
    home = str(project / ".home")
    return dict(
        os.environ,
        HOME=home,
        ICEBREWER_CATALOG="local",
        ICEBREWER_LANG="ko",
        PYICEBERG_HOME=home,
        AWS_CONFIG_FILE=str(project / "none"),
        AWS_SHARED_CREDENTIALS_FILE=str(project / "none"),
    )


def icebrewer(*args, project=PROJECT):
    done = subprocess.run(
        [ICEBREWER, *args],
        cwd=project,
        env=environment(project),
        capture_output=True,
        text=True,
    )
    if done.returncode:
        raise SystemExit(f"icebrewer {' '.join(args)}\n{done.stdout}{done.stderr}")
    return done.stdout


def day_file(day, first):
    orders = [
        first,
        ("라떼", 5000, "paid"),
        ("베이글", 3800, "cancelled"),
        ("아메리카노", 4500, "paid"),
        ("베이글", 3800, "paid"),
        ("라떼", 5000, "cancelled"),
    ]
    text = "order_id,order_date,item,amount,status\n" + "".join(
        f"{day:%m%d}{number:02},{day},{item},{amount},{status}\n"
        for number, (item, amount, status) in enumerate(orders, 1)
    )
    (PROJECT / f"orders/{day}.csv").write_text(text)


def build():
    if PROJECT.exists():
        if not MARK.exists():
            raise SystemExit(f"{PROJECT} exists and was not made by this script")
        shutil.rmtree(PROJECT)
    (PROJECT / "orders").mkdir(parents=True)
    (PROJECT / ".home").mkdir()
    MARK.touch()
    # 행 수는 같고 내용만 조금 다른 이틀 치.
    day_file(TODAY - timedelta(2), ("라떼", 5000, "paid"))
    day_file(YESTERDAY, ("아메리카노", 4500, "paid"))
    (PROJECT / "sales.yaml").write_text(JOB)
    # 그저께는 먼저 적재해 둔다. 어제를 넣어도 남는 것을 보여 주려고.
    icebrewer("run", "sales.yaml", "--date", str(TODAY - timedelta(2)))
    icebrewer("apply", "sales.yaml", "--date", str(TODAY - timedelta(2)))


@contextmanager
def editor(port, project=PROJECT):
    process = subprocess.Popen(
        [ICEBREWER, "ui", "--port", str(port), "--lang", "ko"],
        cwd=project,
        env=dict(environment(project), PYTHONUNBUFFERED="1"),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        for line in process.stdout:
            if found := re.search(r"http://127\.0\.0\.1:\d+\S*", line):
                yield found[0]
                return
        raise SystemExit("The editor did not start")
    finally:
        process.terminate()
        process.wait(10)


def frame(path, width=None, margin=0):
    """대화창의 둥근 모서리에 비친 어두운 배경을 지우고 여백을 둔다."""
    with Image.open(path) as shot:
        dialog = shot.convert("RGB")
    mask = Image.new("L", dialog.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, dialog.width - 1, dialog.height - 1), radius=34, fill=255
    )
    side = (width - dialog.width) // 2 if width else 2
    edge = margin or 2
    out = Image.new(
        "RGB", (dialog.width + 2 * side, dialog.height + 2 * edge), "#f1f5f9"
    )
    out.paste(dialog, (side, edge), mask)
    ImageDraw.Draw(out).rounded_rectangle(
        (side, edge, side + dialog.width - 1, edge + dialog.height - 1),
        radius=34,
        outline="#cbd5e1",
        width=2,
    )
    out.save(path)


PIPELINE = Path("/tmp/dobby-pipeline")
VIDEO = BLOG / "public/images/icebrewer"
# 그래프와 위쪽 막대만 담는다. 오른쪽 패널까지 넣으면 글자가 작아진다.
VIEW = {"width": 1400, "height": 1150}
CROP = {"x": 0, "y": 0, "width": 996, "height": 1150}
FPS = 10

PIPELINE_JOB = """name: Dobby 가게 매출
collect:
  orders: orders.parquet
  members: members.json
  products: products.csv
transform:
  paid:
    title: 결제된 주문
    from: orders
    filter: status = 'paid'
  with_member:
    title: 회원 붙이기
    join: [paid, members]
    by: member_id
    how: left
  with_product:
    title: 상품 붙이기
    join: [with_member, products]
    by: product_id
    how: left
  by_item:
    title: 상품별 합계
    from: with_product
    group_by: {item: item, category: category}
    metrics: {qty: sum(qty), amount: sum(qty * price)}
  by_grade:
    title: 등급별 합계
    from: with_product
    group_by: {grade: grade}
    metrics: {orders: count(*), amount: sum(qty * price)}
serve:
  dobby.paid_orders:
    from: with_product
    mode: overwrite
  dobby.item_sales:
    from: by_item
    mode: overwrite
    check:
      title: 상품 검사
      unique: item
      min_rows: 8
  dobby.grade_sales:
    from: by_grade
    mode: overwrite
"""


def build_pipeline(rows):
    import numpy as np
    import pyarrow as pa
    import pyarrow.parquet

    mark = PIPELINE / ".made-by-icebrewer-screens"
    if PIPELINE.exists():
        if not mark.exists():
            raise SystemExit(f"{PIPELINE} exists and was not made by this script")
        shutil.rmtree(PIPELINE)
    (PIPELINE / ".home").mkdir(parents=True)
    mark.touch()
    random = np.random.default_rng(0)
    members = 1_500_000
    names = "아메리카노 라떼 콜드브루 바닐라라떼 베이글 샌드위치 쿠키 치즈케이크"
    prices = [4500, 5000, 5300, 5500, 3800, 6500, 2500, 6000]
    lines = [
        f"{number},{name},{'커피' if number <= 4 else '푸드'},{price}"
        for number, (name, price) in enumerate(zip(names.split(), prices), 1)
    ]
    (PIPELINE / "products.csv").write_text(
        "\n".join(["product_id,item,category,price", *lines]) + "\n"
    )
    grades = ["bronze", "silver", "gold"]
    (PIPELINE / "members.json").write_text(
        json.dumps(
            [{"member_id": i, "grade": grades[i % 3]} for i in range(1, members + 1)]
        )
    )
    stores = np.array(["강남점", "성수점", "판교점", "해운대점"])
    ordered = random.integers(0, 30_000_000, rows).astype("timedelta64[s]")
    pyarrow.parquet.write_table(
        pa.table(
            {
                "order_id": np.arange(1, rows + 1),
                "member_id": random.integers(1, members + 1, rows),
                "product_id": random.integers(1, 9, rows),
                "qty": random.integers(1, 4, rows),
                "store": stores[random.integers(0, 4, rows)],
                "ordered_at": np.datetime64("2026-01-01T00:00:00") + ordered,
                "status": np.where(random.random(rows) < 0.85, "paid", "cancelled"),
            }
        ),
        PIPELINE / "orders.parquet",
    )
    (PIPELINE / "shop.yaml").write_text(PIPELINE_JOB)
    icebrewer("apply", "shop.yaml", project=PIPELINE)


def record(port, rows):
    """Run the job in the editor and keep what the screen showed, as it showed it."""
    build_pipeline(rows)
    shots = []
    with editor(port, PIPELINE) as url, sync_playwright() as play:
        browser = play.chromium.launch(channel="chrome")
        page = browser.new_page(
            viewport=VIEW,
            device_scale_factor=1.4,
            locale="ko-KR",
            timezone_id=ZONE,
            color_scheme="light",
        )
        page.set_default_timeout(60000)
        page.goto(url)
        page.get_by_text("Dobby 가게 매출", exact=True).click()
        page.locator(".n").first.wait_for()
        page.wait_for_timeout(2000)

        def shoot():
            at = time.monotonic()
            picture = page.screenshot(type="jpeg", quality=92, clip=CROP)
            shots.append((at, picture))

        shoot()
        page.get_by_role("button", name="실행", exact=True).first.click()
        started = time.monotonic()
        while not page.locator("#st", has_text=re.compile("성공|완료")).count():
            if time.monotonic() - started > 180:
                raise SystemExit("The run did not finish")
            shoot()
            page.wait_for_timeout(40)
        for _ in range(12):
            page.wait_for_timeout(150)
            shoot()
        cubes = page.locator(".n .station.written").count()
        browser.close()
    if cubes != 3:
        raise SystemExit(f"Expected an ice cube on 3 tables, found {cubes}")
    encode(shots, started)


def encode(shots, started):
    """Two seconds before the run, the run at real speed, two seconds on the end."""
    pictures = [Image.open(io.BytesIO(data)).convert("RGB") for _, data in shots]
    last = pictures[-1]

    def settled(picture):
        difference = ImageChops.difference(picture, last).convert("L")
        return not difference.point(lambda value: 255 if value > 40 else 0).getbbox()

    end = len(shots) - 1
    while end and settled(pictures[end - 1]):
        end -= 1
    times = [at - started for at, _ in shots[1:]]
    finished = times[end - 1]
    frames = [pictures[0]] * (2 * FPS)
    index = 0
    for tick in range(int(finished * FPS) + 1):
        while index + 1 < len(times) and times[index + 1] <= tick / FPS:
            index += 1
        frames.append(pictures[index + 1] if times[0] <= tick / FPS else pictures[0])
    frames += [last] * (2 * FPS)
    size = (last.width // 2 * 2, last.height // 2 * 2)
    ffmpeg = sorted(
        (Path.home() / "Library/Caches/ms-playwright").glob("ffmpeg-*/ffmpeg-mac")
    )[-1]
    VIDEO.mkdir(parents=True, exist_ok=True)
    target = VIDEO / "pipeline.webm"
    command = [str(ffmpeg), "-loglevel", "error", "-y", "-f", "image2pipe"]
    command += ["-c:v", "mjpeg", "-framerate", str(FPS), "-i", "pipe:0"]
    command += ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34", "-row-mt", "1"]
    command += ["-pix_fmt", "yuv420p", str(target)]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    for frame in frames:
        frame.crop((0, 0, *size)).save(process.stdin, "JPEG", quality=95)
    process.stdin.close()
    if process.wait():
        raise SystemExit("ffmpeg failed")
    last.crop((0, 0, *size)).save(VIDEO / "pipeline-poster.jpg", quality=88)
    check = Path("/tmp/dobby-pipeline/frames")
    check.mkdir(exist_ok=True)
    for name, at in (("start", 0), ("middle", len(frames) // 2), ("end", -1)):
        frames[at].save(check / f"{name}.png")
    for number in range(0, len(frames), FPS):
        frames[number].save(check / f"at-{number // FPS:02}.png")
    print(
        f"{target} {target.stat().st_size / 1e6:.2f} MB, {size[0]}x{size[1]}, "
        f"{len(frames) / FPS:.1f}s, run {finished:.1f}s, {len(shots)} shots, "
        f"longest gap {max(b - a for a, b in zip(times, times[1:])):.2f}s"
    )
    if not 8 <= len(frames) / FPS <= 15:
        print("길이가 8~15초를 벗어났다. --rows를 조정해 다시 찍는다.")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8877)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--only", choices=("stills", "animation"))
    parser.add_argument("--rows", type=int, default=16_000_000)
    args = parser.parse_args()
    if args.only != "stills":
        record(args.port, args.rows)
    if args.only == "animation":
        return
    args.out.mkdir(parents=True, exist_ok=True)
    build()
    errors = []
    with editor(args.port) as url, sync_playwright() as play:
        browser = play.chromium.launch(channel="chrome")
        page = browser.new_page(
            viewport={"width": WIDTH, "height": HEIGHT},
            device_scale_factor=2,
            locale="ko-KR",
            timezone_id=ZONE,
            color_scheme="light",
        )
        page.set_default_timeout(15000)
        page.on("pageerror", lambda error: errors.append(str(error)))

        def settle(milliseconds=1200):
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(milliseconds)

        def open_job():
            page.goto(url)
            settle()
            page.get_by_text("Dobby 매출", exact=True).click()
            page.locator(".n").first.wait_for()
            settle()

        def step(name, tab):
            label = page.get_by_text(name, exact=True)
            page.locator(".n", has=label).first.click()
            settle(500)
            page.get_by_role("tab", name=tab).click()
            settle()

        def shot(name, selector=None):
            page.mouse.move(0, HEIGHT - 1)
            page.wait_for_timeout(300)
            target = page.locator(selector).first if selector else page
            target.screenshot(path=args.out / name, animations="disabled")
            print(args.out / name)

        open_job()
        step("결제된 주문", "설정")
        shot("editor.png")

        page.get_by_role("button", name="미리 보기", exact=True).first.click()
        page.locator("dialog[open]").wait_for()
        settle(2500)
        page.locator("dialog[open]").get_by_text("유입 행 예시").click()
        settle()
        shot("preview.png", "dialog[open]")

        dialog = page.locator("dialog[open]")
        dialog.get_by_role("button", name="실행", exact=True).click()
        settle(2500)
        open_job()
        # 표의 여섯 행이 다 보이게 이 화면만 길게 찍는다.
        page.set_viewport_size({"width": WIDTH, "height": 1000})
        step("dobby.daily_sales", "스냅샷")
        shot("result.png")
        page.set_viewport_size({"width": WIDTH, "height": HEIGHT})

        page.get_by_role("button", name="실행", exact=True).first.click()
        settle()
        page.locator("#rdRunDate").fill(str(YESTERDAY))
        page.locator("#rdRunDate").blur()
        settle()
        shot("run-date.png", "#rdRun")
        # 작은 창이 본문 너비로 늘어나 커 보이지 않게 양옆에 여백을 둔다.
        frame(args.out / "run-date.png", width=1440, margin=40)
        frame(args.out / "preview.png")
        browser.close()
    if errors:
        raise SystemExit(f"page errors: {errors}")
    print(icebrewer("history", "dobby.daily_sales"))


if __name__ == "__main__":
    main()
