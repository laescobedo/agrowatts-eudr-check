#!/usr/bin/env python3
"""Self-test for the EUDR Quick Check plugin. Run: python3 scripts/test_quick_check.py"""
import contextlib
import datetime
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import quick_check as qc  # noqa: E402

TODAY = datetime.date(2026, 12, 12)
EM_DASH = chr(0x2014)


def read(p):
    with open(p, encoding="utf-8") as fh:
        return fh.read()


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = qc.main(list(args))
        except SystemExit as e:
            rc = e.code if isinstance(e.code, int) else 1
    return type("R", (), {"returncode": rc, "stdout": out.getvalue(), "stderr": err.getvalue()})


class Classify(unittest.TestCase):
    def c(self, **kw):
        d = dict(role="operator", size="large", established=None, commodity="coffee", country="BR", today=TODAY)
        d.update(kw)
        return qc.classify(**d)

    def test_dates(self):
        self.assertEqual(self.c()["deadline"], "2026-12-30")
        self.assertEqual(self.c(size="medium")["deadline"], "2026-12-30")
        self.assertEqual(self.c(size="micro", established=True)["deadline"], "2027-06-30")
        self.assertEqual(self.c(size="small", established=True)["deadline"], "2027-06-30")
        self.assertEqual(self.c(size="small", established=False)["deadline"], "2026-12-30")
        self.assertEqual(self.c(size="small", established=True, commodity="wood")["deadline"], "2026-12-30")
        self.assertEqual(self.c(role="trader", size="micro", established=True)["deadline"], "2026-12-30")
        self.assertEqual(self.c(role="producer", size=None)["deadline"], "2026-12-30")
        self.assertEqual(self.c()["cutoff"], "2020-12-31")
        self.assertEqual(self.c()["days_left"], 18)

    def test_simplified_not_for_brazil(self):
        r = self.c(role="micro_small_primary", size="micro", established=True)
        self.assertIn("warn_simplified", r["warnings"])

    def test_mexico_is_standard_risk(self):
        # Mexico: standard risk per EU Commission country classification list.
        self.assertEqual(qc.country_risk("MX"), "standard")
        self.assertEqual(qc.country_risk("mx"), "standard")
        self.assertEqual(self.c(country="MX")["country_risk"], "standard")
        r = self.c(role="micro_small_primary", size="micro", established=True, country="MX")
        self.assertIn("warn_simplified", r["warnings"])
        self.assertEqual(r["effective_role"], "operator")

    def test_country_risk_classes_unchanged(self):
        self.assertEqual(qc.country_risk("BR"), "standard")
        self.assertEqual(qc.country_risk("RU"), "high")
        self.assertEqual(qc.country_risk("ZZ"), "unknown")

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            self.c(role="alien")
        with self.assertRaises(ValueError):
            qc.norm_commodity("bananas")
        self.assertEqual(qc.norm_commodity("Soja"), "soy")


class Rule(unittest.TestCase):
    def test_rule(self):
        self.assertEqual(qc.four_ha_rule("point", 2.5)[0], "pass")
        self.assertEqual(qc.four_ha_rule("point", 4.0)[0], "fail")
        self.assertEqual(qc.four_ha_rule("point", 9)[0], "fail")
        self.assertEqual(qc.four_ha_rule("point", None)[0], "unknown")
        self.assertEqual(qc.four_ha_rule("polygon", 9), ("pass", "poly_big"))
        self.assertEqual(qc.four_ha_rule("polygon", 1), ("pass", "poly_small"))
        self.assertEqual(qc.four_ha_rule("point", 300, cattle=True)[0], "pass")


RING = "[-45.213500, -21.512000], [-45.211000, -21.512300], [-45.210600, -21.510200], [-45.211800, -21.509800], [-45.213300, -21.510100], [-45.213500, -21.512000]"


def gj(coords, kind="Polygon"):
    return '{"type":"Feature","properties":{},"geometry":{"type":"%s","coordinates":%s}}' % (kind, coords)


class Sanity(unittest.TestCase):
    def keys(self, text):
        p, i, r = qc.geojson_sanity(text)
        return [k for k, _ in p]

    def test_valid_polygon(self):
        p, i, r = qc.geojson_sanity(gj("[[%s]]" % RING))
        self.assertEqual(p, [])
        self.assertAlmostEqual(float(i[0][1]["a"]), 6.6, delta=0.3)

    def test_unclosed(self):
        ring = RING.rsplit(", [", 1)[0]
        self.assertIn("unclosed", self.keys(gj("[[%s]]" % ring)))

    def test_swapped_and_projected(self):
        self.assertIn("swap", self.keys(gj("[-21.508500, 145.209800]", "Point")))
        self.assertIn("proj", self.keys(gj("[523000.5, 7620000.5]", "Point")))

    def test_decimals(self):
        self.assertIn("dec", self.keys(gj("[-45.2098, -21.5085]", "Point")))

    def test_bad_type(self):
        self.assertIn("type", self.keys(gj("[[-45.2, -21.5], [-45.1, -21.4]]", "LineString")))

    def test_too_short_ring(self):
        self.assertIn("short", self.keys(gj("[[[-45.200000, -21.500000], [-45.100000, -21.400000], [-45.200000, -21.500000]]]")))


class Cli(unittest.TestCase):
    def test_three_languages_and_funnel(self):
        heads = {"en": "Role and deadline", "es": "Rol y fecha límite", "pt": "Papel e prazo"}
        for lang in ("en", "es", "pt"):
            r = run("--role", "operator", "--size", "large", "--commodity", "coffee", "--lang", lang, "--today", "2026-12-12")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(heads[lang], r.stdout)
            self.assertIn("Agensi.io", r.stdout)
            self.assertIn("agro-watts.com", r.stdout)
            self.assertIn("2026-12-30", r.stdout)
            self.assertNotIn(EM_DASH, r.stdout)

    def test_exit_codes(self):
        r = run("--role", "producer", "--geometry", "point", "--area-ha", "5.2", "--lang", "pt")
        self.assertEqual(r.returncode, 1)
        self.assertIn("polígono", r.stdout)
        r = run("--geometry", "point", "--area-ha", "2.5")
        self.assertEqual(r.returncode, 0)
        r = run("--geometry", "point", "--area-ha", "300", "--commodity", "cattle")
        self.assertEqual(r.returncode, 0)
        r = run("--role", "operator", "--commodity", "bananas", "--size", "large")
        self.assertEqual(r.returncode, 2)
        r = run()
        self.assertEqual(r.returncode, 2)

    def test_geojson_cli(self):
        tmp = tempfile.mkdtemp()
        good = os.path.join(tmp, "g.geojson")
        with open(good, "w", encoding="utf-8") as fh:
            fh.write(gj("[[%s]]" % RING))
        r = run("--geojson", good, "--lang", "es")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("No se encontraron problemas", r.stdout)
        bad = os.path.join(tmp, "b.geojson")
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write("{broken")
        r = run("--geojson", bad)
        self.assertEqual(r.returncode, 1)
        self.assertIn("ERROR", r.stdout)


class Package(unittest.TestCase):
    def test_manifests(self):
        pj = json.loads(read(os.path.join(PLUGIN, ".claude-plugin", "plugin.json")))
        for k in ("name", "version", "description", "author", "license"):
            self.assertIn(k, pj)
        mj = json.loads(read(os.path.join(PLUGIN, ".claude-plugin", "marketplace.json")))
        self.assertEqual(mj["plugins"][0]["name"], pj["name"])
        for k in ("name", "owner", "plugins"):
            self.assertIn(k, mj)

    def test_skill_frontmatter_and_funnel(self):
        t = read(os.path.join(PLUGIN, "skills", "eudr-quick-check", "SKILL.md"))
        self.assertTrue(t.startswith("---\nname: eudr-quick-check\ndescription: "))
        head = t.split("---", 2)[1]
        self.assertLess(len(head), 1500)
        self.assertIn("Agensi.io", t)
        self.assertIn("agro-watts.com", t)

    def test_hygiene(self):
        banned = "RA" + "Me"
        for dp, dn, fn in os.walk(PLUGIN):
            dn[:] = [d for d in dn if d != "__pycache__"]
            for f in fn:
                t = read(os.path.join(dp, f))
                self.assertNotIn(EM_DASH, t, f)
                self.assertNotIn(banned, t, f)
                self.assertEqual([c for c in t if ord(c) >= 0x1F000 or 0x2600 <= ord(c) <= 0x27BF], [], f)


if __name__ == "__main__":
    unittest.main(verbosity=1)
