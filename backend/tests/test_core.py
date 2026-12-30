from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from services.chapters import generate_chapters
from services.dictionary import asl_lex
from services.exporters import export_srt, export_vtt, export_youtube_chapters
from services.search import search_library
from services.sign_speak import normalize_translation_payload


class CoreBackendTests(unittest.TestCase):
    def test_exporters_srt_vtt_youtube(self) -> None:
        segments = [
            {"id": "seg_1", "start_time": 0.5, "end_time": 4.25, "text": "Hello everyone.", "confidence": 0.95},
            {"id": "seg_2", "start_time": 65.0, "end_time": 72.1, "text": "Parking is free.", "confidence": 0.91},
        ]
        srt = export_srt(segments)
        self.assertIn("00:00:00,500 --> 00:00:04,250", srt)
        self.assertIn("00:01:05,000 --> 00:01:12,100", srt)
        self.assertIn("Hello everyone.", srt)

        vtt = export_vtt(segments)
        self.assertTrue(vtt.startswith("WEBVTT\n\n"))
        self.assertIn("00:00:00.500 --> 00:00:04.250", vtt)

        chapters = [
            {"id": "ch_1", "title": "Intro", "start_time": 0.5, "end_time": 60.0},
            {"id": "ch_2", "title": "Parking Info", "start_time": 65.0, "end_time": 120.0},
        ]
        yt = export_youtube_chapters(chapters)
        self.assertEqual(yt.strip().splitlines(), ["00:00 Intro", "01:05 Parking Info"])

    def test_auto_chaptering_detects_topic_shifts(self) -> None:
        segments = [
            {"id": "s1", "start_time": 0.0, "end_time": 12.0, "text": "Free garage parking validation is at the lobby kiosk."},
            {"id": "s2", "start_time": 12.5, "end_time": 24.0, "text": "Overflow parking lots have shuttle buses for drivers."},
            {"id": "s3", "start_time": 26.0, "end_time": 38.0, "text": "Next topic: freelance 1099 taxes and quarterly IRS deadlines."},
            {"id": "s4", "start_time": 38.5, "end_time": 50.0, "text": "Keep receipts for studio camera lighting business tax deductions."},
            {"id": "s5", "start_time": 53.0, "end_time": 65.0, "text": "Finally, spring ASL workshop registration closes Friday."},
            {"id": "s6", "start_time": 65.5, "end_time": 78.0, "text": "Online enrollment forms and youth scholarships are open now."},
        ]
        chapters = generate_chapters(segments)
        self.assertGreaterEqual(len(chapters), 2)
        self.assertEqual(chapters[0]["start_time"], 0.0)
        self.assertEqual(chapters[-1]["end_time"], 78.0)

    def test_hybrid_search_matches_asl_synonym_phrasing(self) -> None:
        videos = [
            {
                "id": "v1",
                "title": "Community Town Hall",
                "signer": "Maya",
                "status": "completed",
                "tags": ["community", "parking"],
                "chapters": [{"id": "ch_1", "title": "Parking", "start_time": 0.0, "end_time": 40.0}],
                "segments": [
                    {
                        "id": "seg_1",
                        "start_time": 10.0,
                        "end_time": 20.0,
                        "text": "Free garage parking validation is available at the lobby kiosk.",
                        "confidence": 0.94,
                    },
                    {
                        "id": "seg_2",
                        "start_time": 22.0,
                        "end_time": 32.0,
                        "text": "The final registration cutoff is Friday at midnight.",
                        "confidence": 0.92,
                    },
                ],
            }
        ]
        # Semantic synonym query: "leave my car" -> matches "garage parking"
        car_hits = search_library(videos, "where to leave my car")
        self.assertTrue(car_hits)
        self.assertEqual(car_hits[0]["segment_id"], "seg_1")

        # Semantic synonym query: "signup deadline" -> matches "registration cutoff"
        reg_hits = search_library(videos, "signup deadline")
        self.assertTrue(reg_hits)
        self.assertEqual(reg_hits[0]["segment_id"], "seg_2")

    def test_sign_speak_normalizer_handles_completed_payload(self) -> None:
        raw = {
            "job_id": "slrtx_12345",
            "status": "completed",
            "translation": "Hello, welcome to our application.",
            "confidence": 0.9482,
            "timestamps": [
                {"text": "Hello,", "start_time": 0.12, "end_time": 0.85, "confidence": 0.96},
                {"text": "welcome to our application.", "start_time": 0.95, "end_time": 2.8, "confidence": 0.93},
            ],
        }
        norm = normalize_translation_payload(raw)
        self.assertEqual(norm["status"], "completed")
        self.assertEqual(norm["job_id"], "slrtx_12345")
        self.assertEqual(len(norm["segments"]), 2)
        self.assertAlmostEqual(norm["segments"][0]["start_time"], 0.12)
        self.assertAlmostEqual(norm["confidence"], 0.9482)

    def test_sign_speak_normalizer_handles_live_iris5_gaze_schema(self) -> None:
        live = {
            "caption_file": None,
            "completed_at": 1798035410,
            "confidence": 0.9925651232280226,
            "created_at": 1798035383,
            "error": None,
            "id": "slrtx_ac7bd0d2b5a649ec8bbf0752c0c5310b",
            "language": "en",
            "model": "iris.5.gaze",
            "object": "sign.translation",
            "segments": [
                {
                    "end": 6.8,
                    "id": "seg_2d9acbd7ac114877abea1bc1e5ec4c9a",
                    "start": 3.32,
                    "text": "Happy birthday to you!",
                }
            ],
            "sign_language": "ase",
            "status": "completed",
            "text": "Happy birthday to you!",
            "usage": {"input_seconds": 10.76},
        }
        norm = normalize_translation_payload(live)
        self.assertEqual(norm["status"], "completed")
        self.assertEqual(norm["job_id"], "slrtx_ac7bd0d2b5a649ec8bbf0752c0c5310b")
        self.assertEqual(norm["translation"], "Happy birthday to you!")
        self.assertAlmostEqual(norm["input_seconds"], 10.76)
        self.assertEqual(len(norm["segments"]), 1)
        self.assertEqual(norm["segments"][0]["id"], "seg_2d9acbd7ac114877abea1bc1e5ec4c9a")
        self.assertAlmostEqual(norm["segments"][0]["start_time"], 3.32)
        self.assertAlmostEqual(norm["segments"][0]["end_time"], 6.8)

    def test_asl_lex_closest_word_handles_typos_inflections_and_synonyms(self) -> None:
        status = asl_lex.status()
        self.assertTrue(status["loaded"])
        self.assertGreater(status["count"], 2000)

        # Inflected Sign-to-Search output ("Families.") -> matches ASL-LEX "family"
        fam_matches = asl_lex.find_closest("Families.", limit=5)
        self.assertTrue(fam_matches)
        self.assertEqual(fam_matches[0]["word"].lower(), "family")
        self.assertTrue(fam_matches[0]["handshape"])

        # Typo / OCR error ("familys") -> finds "family"
        typo_matches = asl_lex.find_closest("familys", limit=5)
        self.assertTrue(any(m["word"].lower() == "family" for m in typo_matches))

        # Semantic synonym ("vehicle") -> surfaces "car" / "drive"
        syn_matches = asl_lex.find_closest("vehicle", limit=6)
        self.assertTrue(any(m["word"].lower() in {"car", "drive"} for m in syn_matches))


if __name__ == "__main__":
    unittest.main()
