import unittest
import json
from pathlib import Path

from scripts.generate_sites import (
    Site,
    _extract_site,
    _pages_url,
    _request_json,
    _sort_sites,
    build_markdown,
    build_sites_json,
    fetch_sites,
    parse_extra_repos,
)


class GenerateSitesTests(unittest.TestCase):
    def test_filmlife_is_excluded_from_site_index(self):
        self.assertIsNone(_extract_site("lzq1206", {"name": "FilmLife", "has_pages": True}))
        root = Path(__file__).resolve().parents[1]
        sites = json.loads((root / "sites.json").read_text(encoding="utf-8"))
        self.assertNotIn("FilmLife", [site["name"] for site in sites])

    def test_extract_site_prefers_homepage(self):
        repo = {"name": "demo", "homepage": "https://example.com", "has_pages": True, "description": "desc"}
        site = _extract_site("lzq1206", repo)
        self.assertIsNotNone(site)
        self.assertEqual(site.url, "https://example.com")

    def test_extract_site_falls_back_to_pages(self):
        repo = {"name": "demo", "homepage": "", "has_pages": True, "description": ""}
        site = _extract_site("lzq1206", repo)
        self.assertIsNotNone(site)
        self.assertEqual(site.url, "https://lzq1206.github.io/demo/")
        self.assertIn("GitHub Pages 站点", site.description)

    def test_extract_site_uses_canonical_custom_domain_override(self):
        repo = {"name": "Poetry-Whisper", "homepage": "https://lzq1206.github.io/Poetry-Whisper/", "has_pages": True}
        site = _extract_site("lzq1206", repo)
        self.assertIsNotNone(site)
        self.assertEqual(site.url, "https://poetry.rainywhisper.com/")
        self.assertIn("古典诗词", site.description)

    def test_extract_site_uses_aiweb_custom_domain_override(self):
        site = _extract_site("lzq1206", {"name": "AIWeb", "has_pages": False})
        self.assertIsNotNone(site)
        self.assertEqual(site.url, "https://aiweb.rainywhisper.com/")

    def test_extract_site_uses_retrowhisper_custom_domain_override(self):
        site = _extract_site("lzq1206", {"name": "RetroWhisper", "has_pages": False})
        self.assertIsNotNone(site)
        self.assertEqual(site.url, "https://retro.rainywhisper.com/")

    def test_extract_site_uses_subwaywhisper_custom_domain_override(self):
        site = _extract_site("lzq1206", {"name": "SubwayWhisper", "has_pages": False})
        self.assertIsNotNone(site)
        self.assertEqual(site.url, "https://subway.rainywhisper.com/")
        self.assertIn("通勤路线可达范围", site.description)

    def test_extract_site_uses_filmwhisper_custom_domain_override(self):
        site = _extract_site("lzq1206", {"name": "FilmWhisper", "homepage": "https://lzq1206.github.io/FilmWhisper/", "has_pages": True})
        self.assertIsNotNone(site)
        self.assertEqual(site.url, "https://film.rainywhisper.com/")
        self.assertIn("45 种胶片", site.description)
        self.assertIn("本地处理", site.description)
        payload = json.loads(build_sites_json([site]))[0]
        self.assertEqual(payload["preview_url"], "screenshots/film-rainywhisper-com.png")

    def test_published_new_sites_order(self):
        root = Path(__file__).resolve().parents[1]
        sites = json.loads((root / "sites.json").read_text(encoding="utf-8"))
        self.assertEqual(
            [(site["name"], site["url"]) for site in sites[1:7]],
            [
                ("StarWhisper", "https://lzq1206.github.io/StarWhisper/"),
                ("longvideo", "https://longvideo.rainywhisper.com/"),
                ("HaloWhisper", "https://lzq1206.github.io/HaloWhisper/"),
                ("WeatherWhisper", "https://climate.rainywhisper.com/"),
                ("CloudWhisper", "https://lzq1206.github.io/CloudWhisper/"),
                ("MeteorWhisper", "https://lzq1206.github.io/MeteorWhisper/"),
            ],
        )
        self.assertEqual(sites[0]["name"], "notam-whisper")
        self.assertEqual(sum(site["name"] == "FilmWhisper" for site in sites), 1)
        film = sites[7]
        self.assertEqual(film["name"], "FilmWhisper")
        self.assertEqual(film["url"], "https://film.rainywhisper.com/")
        self.assertEqual((root / film["preview_url"]).read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_pages_url_for_user_site(self):
        self.assertEqual(_pages_url("lzq1206", "lzq1206.github.io"), "https://lzq1206.github.io/")

    def test_build_markdown_contains_intro(self):
        markdown = build_markdown("lzq1206", [])
        self.assertIn("自动聚合", markdown)
        self.assertIn("暂未发现已部署的网站", markdown)

    def test_build_markdown_handles_non_http_url_preview(self):
        markdown = build_markdown("lzq1206", [Site(name="local", url="ftp://local", description="desc", updated_at=None)])
        self.assertIn("预览不可用", markdown)
        self.assertIn("最近更新时间：未知", markdown)

    def test_build_markdown_marks_missing_homepage_screenshot(self):
        markdown = build_markdown(
            "lzq1206",
            [Site(name="demo", url="https://missing-preview.example/", description="desc", updated_at=None)],
        )
        self.assertIn("首页截图待更新", markdown)
        self.assertNotIn("![demo 预览图]", markdown)

    def test_build_sites_json_serializes_sites(self):
        payload = build_sites_json([Site(name="demo", url="https://example.com", description="desc", updated_at=None)])
        self.assertIn('"name": "demo"', payload)
        self.assertIn('"url": "https://example.com"', payload)
        self.assertIn('"preview_url":', payload)

    def test_sort_sites_uses_curated_homepage_order(self):
        names = [
            "QuantWhisper", "RetroWhisper", "notam-whisper", "AIWeb", "MeteorWhisper",
            "SubwayWhisper", "OrbitWhisper", "FilmWhisper", "longvideo", "StarWhisper", "CloudWhisper", "HaloWhisper", "WeatherWhisper",
        ]
        sites = [Site(name=name, url=f"https://{name}.example.com", description="", updated_at=None) for name in names]
        self.assertEqual(
            [site.name for site in _sort_sites(sites)],
            [
                "notam-whisper", "StarWhisper", "longvideo", "HaloWhisper", "WeatherWhisper", "CloudWhisper", "MeteorWhisper", "FilmWhisper", "SubwayWhisper",
                "AIWeb", "OrbitWhisper", "RetroWhisper", "QuantWhisper",
            ],
        )

    def test_parse_extra_repos_deduplicates_and_strips(self):
        repos = parse_extra_repos(" owner/repo ,owner/repo,foo/bar ")
        self.assertEqual(repos, ["owner/repo", "foo/bar"])

    def test_parse_extra_repos_rejects_invalid_format(self):
        with self.assertRaises(ValueError):
            parse_extra_repos("bad/repo/name")

    def test_parse_extra_repos_rejects_path_traversal_in_repo_name(self):
        with self.assertRaises(ValueError):
            parse_extra_repos("owner/../repo")

    def test_fetch_sites_rejects_invalid_username(self):
        with self.assertRaises(ValueError):
            fetch_sites("bad/name")

    def test_request_json_rejects_non_github_users_api_url(self):
        with self.assertRaises(ValueError):
            _request_json("https://example.com/repos", None)


if __name__ == "__main__":
    unittest.main()
