#!/usr/bin/env python3
"""Generate README for deployed websites under a GitHub user."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen


API_BASE = "https://api.github.com"
DEFAULT_USERNAME = "lzq1206"
EXCLUDED_REPOS = {"family", "hub"}
# Keep the homepage focused on the user's preferred collection order. New
# sites that are not listed here are appended using the normal freshness sort.
CURATED_SITE_ORDER = (
    "notam-whisper",
    "StarWhisper",
    "longvideo",
    "HaloWhisper",
    "WeatherWhisper",
    "CloudWhisper",
    "MeteorWhisper",
    "FilmWhisper",
    "SubwayWhisper",
    "AIWeb",
    "CosmosWhisper",
    "OrbitWhisper",
    "CulturalWhisper",
    "Poetry-Whisper",
    "RetroWhisper",
    "Milkyseas",
    "railwaystar",
    "MirageWhisper",
    "SunsetWhisper",
    "webwhisper",
    "QuantWhisper",
)
CURATED_SITE_ORDER_INDEX = {name.casefold(): index for index, name in enumerate(CURATED_SITE_ORDER)}
# Keep preview images in this Pages repository.  Same-origin paths remain
# available when raw.githubusercontent.com is unavailable or filtered.
PREVIEW_PATH_PREFIX = "screenshots"
INTRO_OVERRIDES = {
    "longvideo": "B站长视频精选，浏览适合长时间观看的视频。",
    "meteorwhisper": "流星雨可见流量预测与全天鱼眼模拟工具。",
    "filmwhisper": "浏览器中的胶片模拟与照片调色工具，提供 45 种胶片色彩、RGB 曲线和前后对比，支持 RAW 与 16 位 TIFF 处理及高清导出；照片仅在本地处理。",
    "aiweb": "AI 小项目灵感库，聚合值得打开的开源工具、界面实验与 Vibe Coding 项目。",
    "retrowhisper": "复古游戏、模拟器与像素工具目录，按复古主题整理值得保存的开源项目。",
    "poetry-whisper": "古典诗词格律写作助手，围绕格律校验、词牌与意象提示提供交互式创作支持，帮助把灵感整理成更合乎传统韵律的诗词作品。",
    "notam-whisper": "面向火箭发射观测的 NOTAM / MSI / NavWarnings 聚合器，会自动抓取、过滤并整理航空与航海通告，导出 CSV 和 KML 供地图与 Google Earth 查看，适合快速判断发射窗口附近的通告影响。",
    "orbitwhisper": "3D 在轨资产可视化与碰撞风险监控终端，围绕轨道卫星位置、动态风险和决策辅助展开，把高精度空间避碰分析做成可交互的网页面板。",
    "sunsetwhisper": "中国主要城市朝霞 / 晚霞预报页，基于分层云量、湿度、气溶胶与太阳路径判断观测机会，每日自动生成静态数据并部署到 GitHub Pages。",
    "railwaystar": "中国高铁暗夜巡礼地图，面向高铁线路沿线的夜景与暗夜观测兴趣展示，适合用地图方式快速浏览线路与观测点。",
    "webwhisper": "可匿名发帖的演示站，带有算法调控后台和虚拟内容展示，适合作为 Web 产品演示、信息流实验或互动原型页面。",
    "quantwhisper": "EXP-0004 虚拟组合看板，展示每日净值、基准对比、月度收益、持仓快照、最新调仓和比较指标，并支持 GitHub Actions 自动部署与 Telegram 汇报。",
    "weatherwhisper": "面向中国主要城市的气候可视化站，采用 WeatherSpark 风格展示年内温度、降水、湿度、风、云量和旅游建议，并支持地图选站与月度细节浏览。",
    "culturalwhisper": "全国重点文物保护单位地图页，支持 KML / GeoJSON 导入、搜索、批次与省份筛选、点位详情查看和统计汇总，方便把文保名录快速落到地图上。",
    "miragewhisper": "基于 GFS 分层温度数据的海市蜃楼与绿闪预报站，利用逆温层结构、云量和海温等信息评估未来多天的观测概率，并提供城市排行与热图展示。",
    "milkyseas": "多地点荧光海预测与可视化站点，定时抓取海洋与天气预报，输出中国沿海/近海城市的高概率评分、趋势图和历史快照，帮助判断荧光海观测机会。",
    "subwaywhisper": "通勤路线可达范围分析地图，可按出发点、时段和出行方式查看公交、骑行或驾车的真实路网边界。",
    "cosmoswhisper": "根据观测地点与当前时间实时绘制的交互式星图，整合星座、银河、黄道、天赤道、行星与月相，并展示晨昏和日照状态；同时提供可见天区、活动星盘及 Widgy、Watch 等使用版本。",
    "noisewhisper": "浏览器端实时主动降噪工具，使用麦克风采集环境噪声并通过外接扬声器生成反相声波，提供 FxLMS 等降噪模式、声学路径校准与本地处理。",
    "cloudwhisper": "东亚卫星云图与 ECMWF IFS、NOAA GFS 分层云量预报对比工具，展示卫星实况、云层结构以及模式历史检验和未来预报。",
    "pricewhisper": "微观经济生命周期价格模拟器。",
    "filmlife": "基于 Fotufilm 引擎的浏览器胶片模拟演示，支持照片与视频胶片效果处理。",
    "musicwhisper": "手机优先的复古网络音乐播放器，结合 iPod 转盘操作、步频与位置场景推荐音乐并调整 EQ；本地导入音频仅在浏览器中使用。",
    "starsoft": "星点柔焦工具，提供 Windows/macOS 本机引擎与网页前端，支持 RAW、TIFF、JPG 星点识别和柔焦处理；图像在本机处理。",
}
# Some repositories retain a GitHub Pages homepage while their public site has
# moved to a custom domain. Keep these canonical links stable across refreshes.
SITE_URL_OVERRIDES = {
    "halowhisper": "https://lzq1206.github.io/HaloWhisper/",
    "starwhisper": "https://lzq1206.github.io/StarWhisper/",
    "cloudwhisper": "https://lzq1206.github.io/CloudWhisper/",
    "longvideo": "https://longvideo.rainywhisper.com/",
    "meteorwhisper": "https://lzq1206.github.io/MeteorWhisper/",
    "filmwhisper": "https://film.rainywhisper.com/",
    "aiweb": "https://aiweb.rainywhisper.com/",
    "retrowhisper": "https://retro.rainywhisper.com/",
    "notam-whisper": "https://rocket.rainywhisper.com/",
    "subwaywhisper": "https://subway.rainywhisper.com/",
    "orbitwhisper": "https://orbit.rainywhisper.com/",
    "sunsetwhisper": "https://sunset.rainywhisper.com/",
    "miragewhisper": "https://mirage.rainywhisper.com/",
    "weatherwhisper": "https://climate.rainywhisper.com/",
    "railwaystar": "https://railwaystar.rainywhisper.com/",
    "webwhisper": "https://web.rainywhisper.com/",
    "quantwhisper": "https://quant.rainywhisper.com/",
    "culturalwhisper": "https://cultural.rainywhisper.com/",
    "milkyseas": "https://milkyseas.rainywhisper.com/",
    "poetry-whisper": "https://poetry.rainywhisper.com/",
    "cosmoswhisper": "https://cosmos.rainywhisper.com/",
}
# GitHub username constraints: starts with alnum, continues with alnum/_/-, max 39 chars.
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9_-]{0,38})$")
# Matches owner/repo where both parts are alnum-bounded and can contain underscores/hyphens in-between.
REPO_FULL_NAME_PATTERN = re.compile(
    r"^[A-Za-z0-9](?:[A-Za-z0-9_-]*[A-Za-z0-9])?/[A-Za-z0-9](?:[A-Za-z0-9_-]*[A-Za-z0-9])?$"
)


@dataclass
class Site:
    name: str
    url: str
    description: str
    updated_at: dt.datetime | None


def _is_http_url(value: str | None) -> bool:
    if not value:
        return False
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _pages_url(username: str, repo_name: str) -> str:
    if repo_name.lower() == f"{username.lower()}.github.io":
        return f"https://{username}.github.io/"
    return f"https://{username}.github.io/{quote(repo_name, safe='')}/"


def _site_slug(url: str) -> str:
    parsed = urlparse(url)
    host = (parsed.hostname or "site").replace("www.", "")
    path = parsed.path.strip("/")
    if path:
        path = re.sub(r"[^a-zA-Z0-9]+", "-", path).strip("-").lower()
        return f"{host.replace('.', '-')}-{path}".lower()
    return host.replace('.', '-').lower()


def _preview_path(url: str) -> str:
    """Return the manually maintained, same-origin cover path for a site."""
    return f"{PREVIEW_PATH_PREFIX}/{_site_slug(url)}.png"


def _validate_username(username: str) -> None:
    if not USERNAME_PATTERN.fullmatch(username):
        raise ValueError("Invalid GitHub username format")


def _parse_updated_at(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    try:
        return dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def _validate_repo_full_name(full_name: str) -> None:
    if not REPO_FULL_NAME_PATTERN.fullmatch(full_name):
        raise ValueError(f"Invalid repo full name format: {full_name}")


def _extract_repo_owner(repo: dict, fallback: str) -> str:
    owner = repo.get("owner")
    if isinstance(owner, dict):
        login = str(owner.get("login", "")).strip()
        if login:
            return login
    return fallback


def _extract_site(pages_owner: str, repo: dict) -> Site | None:
    repo_name = str(repo.get("name", "")).strip().lower()
    if repo_name in EXCLUDED_REPOS:
        return None

    homepage = SITE_URL_OVERRIDES.get(repo_name, (repo.get("homepage") or "").strip())
    has_pages = bool(repo.get("has_pages"))

    if _is_http_url(homepage):
        url = homepage
    elif has_pages:
        url = _pages_url(pages_owner, repo.get("name", ""))
    else:
        return None

    repo_name = str(repo.get("name", "")).strip()
    description = _enrich_description(repo_name, url, (repo.get("description") or "").strip())
    return Site(
        name=repo_name or "unknown",
        url=url,
        description=description,
        updated_at=_parse_updated_at(repo.get("updated_at")),
    )


def _enrich_description(repo_name: str, url: str, base_description: str) -> str:
    key = repo_name.strip().lower()
    override = INTRO_OVERRIDES.get(key)
    if override:
        return override

    host = (urlparse(url).hostname or "").replace("www.", "")
    if base_description:
        return base_description
    if host.endswith("github.io"):
        return f"这是 {repo_name} 的 GitHub Pages 站点，提供在线浏览与静态部署。"
    return f"这是 {repo_name} 的在线主页，提供对应项目的页面与预览。"


def _request_json(url: str, token: str | None) -> list[dict]:
    if not url.startswith(f"{API_BASE}/users/"):
        raise ValueError("Only GitHub users API URLs are allowed")

    headers = {"Accept": "application/vnd.github+json", "User-Agent": "hub-site-indexer"}
    if token:
        headers["Authorization"] = "Bearer " + token

    request = Request(url, headers=headers)
    with urlopen(request) as response:
        return json.loads(response.read().decode("utf-8"))


def _request_repo(full_name: str, token: str | None) -> dict:
    _validate_repo_full_name(full_name)

    headers = {"Accept": "application/vnd.github+json", "User-Agent": "hub-site-indexer"}
    if token:
        headers["Authorization"] = "Bearer " + token

    request = Request(f"{API_BASE}/repos/{full_name}", headers=headers)
    with urlopen(request) as response:
        return json.loads(response.read().decode("utf-8"))


def parse_extra_repos(value: str | None) -> list[str]:
    if not value:
        return []
    repos: list[str] = []
    seen: set[str] = set()
    for item in value.split(","):
        full_name = item.strip()
        if not full_name or full_name in seen:
            continue
        _validate_repo_full_name(full_name)
        repos.append(full_name)
        seen.add(full_name)
    return repos


def fetch_sites(
    username: str,
    token: str | None = None,
    extra_repos: Iterable[str] | None = None,
) -> list[Site]:
    _validate_username(username)
    sites: list[Site] = []
    seen: set[str] = set()
    seen_repos: set[str] = set()
    page = 1

    while True:
        repos = _request_json(
            f"{API_BASE}/users/{username}/repos?per_page=100&page={page}&type=owner&sort=updated",
            token,
        )
        if not repos:
            break

        for repo in repos:
            site = _extract_site(_extract_repo_owner(repo, username), repo)
            if not site or site.url in seen:
                continue
            sites.append(site)
            seen.add(site.url)
            seen_repos.add(str(repo.get("full_name", "")).lower())
        page += 1

    for full_name in extra_repos or []:
        if full_name.lower() in seen_repos:
            continue
        repo = _request_repo(full_name, token)
        site = _extract_site(_extract_repo_owner(repo, username), repo)
        if not site or site.url in seen:
            continue
        sites.append(site)
        seen.add(site.url)

    return _sort_sites(sites)


def _format_site_updated_at(site: Site) -> str:
    if not site.updated_at:
        return "最近更新时间：未知"
    return f"最近更新时间：{site.updated_at.strftime('%Y-%m-%d %H:%M UTC')}"


def _site_sort_key(site: Site) -> tuple[int, float, str]:
    timestamp = site.updated_at.timestamp() if site.updated_at else 0.0
    return (0 if site.updated_at else 1, -timestamp, site.name.lower())


def _sort_sites(sites: Iterable[Site]) -> list[Site]:
    """Return curated sites first, then any future additions by freshness."""
    fallback_index = len(CURATED_SITE_ORDER_INDEX)
    return sorted(
        sites,
        key=lambda site: (
            CURATED_SITE_ORDER_INDEX.get(site.name.casefold(), fallback_index),
            _site_sort_key(site),
        ),
    )


def build_markdown(username: str, sites: Iterable[Site]) -> str:
    _validate_username(username)
    rows: list[str] = []
    for site in sites:
        preview = (
            _preview_path(site.url)
            if _is_http_url(site.url)
            else None
        )
        rows.append(
            "\n".join(
                [
                    f"### [{site.name}]({site.url})",
                    "",
                    site.description,
                    "",
                    _format_site_updated_at(site),
                    "",
                    (
                        f"![{site.name} 预览图]({preview})"
                        if preview and Path(preview).is_file()
                        else "首页截图待更新" if preview else "预览不可用"
                    ),
                    "",
                ]
            )
        )

    content = "\n".join(rows) if rows else "暂未发现已部署的网站。"
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    return "\n".join(
        [
            "# hub",
            "",
            f"自动聚合 [@{username}](https://github.com/{username}) 及附加仓库的已部署网站地址、简介与预览。",
            "",
            "截图图片存放在本仓库的 `screenshots/` 目录中（仅手动更新，不自动刷新）",
            "",
            f"_最后更新：{now}_",
            "",
            "## 网站列表",
            "",
            content.rstrip(),
            "",
        ]
    )


def build_sites_json(sites: Iterable[Site]) -> str:
    payload = [
        {
            "name": site.name,
            "url": site.url,
            "description": site.description,
            "updated_at": site.updated_at.strftime("%Y-%m-%dT%H:%M:%SZ") if site.updated_at else None,
            "slug": _site_slug(site.url),
            "preview_url": _preview_path(site.url),
        }
        for site in sites
    ]
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a website index README from GitHub repos")
    parser.add_argument("--username", default=os.getenv("GITHUB_USERNAME", DEFAULT_USERNAME))
    parser.add_argument("--token", default=os.getenv("GITHUB_TOKEN"))
    parser.add_argument("--extra-repos", default=os.getenv("GITHUB_EXTRA_REPOS", ""))
    parser.add_argument("--output", default="README.md")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sites = fetch_sites(args.username, args.token, parse_extra_repos(args.extra_repos))
    markdown = build_markdown(args.username, sites)
    with open(args.output, "w", encoding="utf-8") as file:
        file.write(markdown)
    with open("sites.json", "w", encoding="utf-8") as file:
        file.write(build_sites_json(sites))


if __name__ == "__main__":
    main()
