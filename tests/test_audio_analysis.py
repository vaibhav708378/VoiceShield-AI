import io
import sys
import tempfile
import unittest
from pathlib import Path
from io import StringIO
from subprocess import CompletedProcess
from unittest.mock import Mock, patch

import numpy as np
import soundfile as sf

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "ai-engine"))

from inference.audio_analysis import (  # noqa: E402
    AudioInputError,
    DecodedAudio,
    DeepfakeClassifier,
    ModelUnavailableError,
    decode_audio,
    prepare_audio_samples,
)
from inference.predict import predict_audio


def make_wav(
    sample_rate: int = 44_100,
    duration: float = 1.0,
    format: str = "WAV",
    amplitude: float = 0.5,
) -> bytes:
    sample_count = int(sample_rate * duration)
    tone = amplitude * np.sin(
        2 * np.pi * 440 * np.arange(sample_count) / sample_rate
    ).astype(np.float32)
    stereo = np.column_stack((tone, tone))
    output = io.BytesIO()
    sf.write(output, stereo, sample_rate, format=format)
    return output.getvalue()


def make_decoded_audio(duration: float = 1.0, amplitude: float = 0.2) -> DecodedAudio:
    sample_count = int(16_000 * duration)
    samples = amplitude * np.sin(
        2 * np.pi * 440 * np.arange(sample_count) / 16_000
    )
    return DecodedAudio(samples.astype(np.float32), 16_000, duration)


class AudioAnalysisTests(unittest.TestCase):
    def test_decode_resamples_and_downmixes_stereo(self):
        decoded = decode_audio(make_wav())
        self.assertEqual(decoded.sample_rate, 16_000)
        self.assertEqual(decoded.samples.ndim, 1)
        self.assertAlmostEqual(decoded.duration_seconds, 1.0, places=2)
        self.assertEqual(decoded.samples.size, 16_000)

    def test_decode_rejects_empty_and_too_short_audio(self):
        with self.assertRaises(AudioInputError):
            decode_audio(b"")
        with self.assertRaises(AudioInputError):
            decode_audio(make_wav(duration=0.1))
        with self.assertRaises(AudioInputError):
            decode_audio(b"not an audio file")
        with self.assertRaises(AudioInputError):
            decode_audio(make_wav(sample_rate=16_000, duration=61))
        with self.assertRaises(AudioInputError):
            decode_audio(make_wav(sample_rate=192_000))

    def test_decode_reads_flac_and_preserves_duration(self):
        decoded = decode_audio(make_wav(format="FLAC", duration=1.5))

        self.assertEqual(decoded.sample_rate, 16_000)
        self.assertAlmostEqual(decoded.duration_seconds, 1.5, places=2)
        self.assertEqual(decoded.samples.size, 24_000)

    def test_m4a_requires_ffmpeg_when_no_decoder_is_installed(self):
        m4a_header = b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00"
        with patch("inference.audio_analysis.shutil.which", return_value=None):
            with self.assertRaisesRegex(AudioInputError, "requires FFmpeg"):
                decode_audio(m4a_header)

    def test_decode_rejects_input_over_memory_limit(self):
        with patch("inference.audio_analysis.MAX_AUDIO_BYTES", 8):
            with self.assertRaisesRegex(AudioInputError, "must not exceed"):
                decode_audio(b"123456789")

    def test_m4a_uses_ffmpeg_and_decodes_to_model_format(self):
        m4a_header = b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00"
        pcm = np.full(16_000, 0.1, dtype="<f4").tobytes()
        completed = CompletedProcess(
            args=["ffmpeg"],
            returncode=0,
            stdout=pcm,
            stderr=b"",
        )
        with (
            patch("inference.audio_analysis.shutil.which", return_value="ffmpeg.exe"),
            patch("inference.audio_analysis.subprocess.run", return_value=completed) as run,
        ):
            decoded = decode_audio(m4a_header)

        self.assertEqual(decoded.sample_rate, 16_000)
        self.assertEqual(decoded.samples.size, 16_000)
        self.assertEqual(run.call_args.args[0][0], "ffmpeg.exe")
        self.assertEqual(run.call_args.kwargs["input"], m4a_header)
        self.assertIn("pcm_f32le", run.call_args.args[0])

    def test_ffmpeg_rejects_corrupted_m4a_without_leaking_decoder_output(self):
        m4a_header = b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00"
        completed = CompletedProcess(
            args=["ffmpeg"],
            returncode=1,
            stdout=b"",
            stderr=b"private decoder detail",
        )
        with (
            patch("inference.audio_analysis.shutil.which", return_value="ffmpeg.exe"),
            patch("inference.audio_analysis.subprocess.run", return_value=completed),
        ):
            with self.assertRaisesRegex(AudioInputError, "could not decode") as error:
                decode_audio(m4a_header)

        self.assertNotIn("private decoder detail", str(error.exception))

    def test_prepare_audio_samples_rejects_invalid_sample_rates_and_channels(self):
        with self.assertRaisesRegex(AudioInputError, "sample rate"):
            prepare_audio_samples(np.ones(16_000), 0)
        with self.assertRaisesRegex(AudioInputError, "sample rate"):
            prepare_audio_samples(np.ones(16_000), 192_000)
        with self.assertRaisesRegex(AudioInputError, "channels"):
            prepare_audio_samples(np.ones((16_000, 3)), 16_000)

    def test_classifier_caches_pipeline_and_returns_scores(self):
        inference_pipeline = Mock(
            return_value=[
                {"label": "real", "score": 0.2},
                {"label": "fake", "score": 0.8},
            ]
        )
        factory = Mock(return_value=inference_pipeline)
        classifier = DeepfakeClassifier(pipeline_factory=factory)
        audio = make_decoded_audio()

        first = classifier.classify(audio)
        classifier.classify(audio)

        self.assertEqual(first["label"], "fake")
        self.assertEqual(first["confidence"], 0.8)
        self.assertEqual(first["fake_probability"], 0.8)
        self.assertEqual(first["model_status"], "available")
        self.assertEqual(first["chunk_predictions"][0]["start_seconds"], 0)
        self.assertGreaterEqual(first["processing_time_seconds"], 0)
        factory.assert_called_once()

    def test_classifier_marks_low_margin_as_uncertain(self):
        inference_pipeline = Mock(
            return_value=[
                {"label": "real", "score": 0.51},
                {"label": "fake", "score": 0.49},
            ]
        )
        classifier = DeepfakeClassifier(pipeline_factory=Mock(return_value=inference_pipeline))
        audio = make_decoded_audio()

        result = classifier.classify(audio)

        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(result["label"], "uncertain")

    def test_classifier_reports_model_failures(self):
        classifier = DeepfakeClassifier(
            pipeline_factory=Mock(side_effect=OSError("model offline"))
        )
        audio = make_decoded_audio()

        with self.assertRaises(ModelUnavailableError):
            classifier.classify(audio)

    def test_classifier_rejects_out_of_range_model_scores(self):
        classifier = DeepfakeClassifier(
            pipeline_factory=Mock(
                return_value=Mock(
                    return_value=[
                        {"label": "real", "score": -0.1},
                        {"label": "fake", "score": 1.1},
                    ]
                )
            )
        )
        audio = make_decoded_audio()

        with self.assertRaises(ModelUnavailableError):
            classifier.classify(audio)

    def test_long_recording_is_split_into_overlapping_chunks(self):
        inference_pipeline = Mock(
            return_value=[
                {"label": "real", "score": 0.4},
                {"label": "fake", "score": 0.6},
            ]
        )
        classifier = DeepfakeClassifier(
            pipeline_factory=Mock(return_value=inference_pipeline)
        )

        result = classifier.classify(make_decoded_audio(duration=26))

        self.assertEqual(inference_pipeline.call_count, 4)
        self.assertEqual(
            [
                (chunk["start_seconds"], chunk["end_seconds"])
                for chunk in result["chunk_predictions"]
            ],
            [(0, 10), (8, 18), (16, 26), (24, 26)],
        )
        self.assertEqual(result["aggregation_method"], "duration_weighted_mean")
        self.assertAlmostEqual(result["scores"]["fake"], 0.6)
        self.assertEqual(result["duration_seconds"], 26)

    def test_chunk_configuration_controls_duration_and_overlap(self):
        inference_pipeline = Mock(
            return_value=[
                {"label": "real", "score": 0.6},
                {"label": "fake", "score": 0.4},
            ]
        )
        classifier = DeepfakeClassifier(
            pipeline_factory=Mock(return_value=inference_pipeline)
        )
        with (
            patch("inference.audio_analysis.AUDIO_CHUNK_SECONDS", 5),
            patch("inference.audio_analysis.AUDIO_CHUNK_OVERLAP_SECONDS", 1),
        ):
            result = classifier.classify(make_decoded_audio(duration=12))

        self.assertEqual(inference_pipeline.call_count, 3)
        self.assertEqual(
            [
                (chunk["start_seconds"], chunk["end_seconds"])
                for chunk in result["chunk_predictions"]
            ],
            [(0, 5), (4, 9), (8, 12)],
        )

    def test_recording_aggregation_averages_scores_without_boosting_them(self):
        inference_pipeline = Mock(
            side_effect=[
                [
                    {"label": "real", "score": 0.1},
                    {"label": "fake", "score": 0.9},
                ],
                [
                    {"label": "real", "score": 0.7},
                    {"label": "fake", "score": 0.3},
                ],
                [
                    {"label": "real", "score": 0.7},
                    {"label": "fake", "score": 0.3},
                ],
            ]
        )
        classifier = DeepfakeClassifier(
            pipeline_factory=Mock(return_value=inference_pipeline)
        )

        result = classifier.classify(make_decoded_audio(duration=18))

        self.assertAlmostEqual(result["real_probability"], 0.4)
        self.assertAlmostEqual(result["fake_probability"], 0.6)
        self.assertLess(
            result["confidence"],
            max(chunk["confidence"] for chunk in result["chunk_predictions"]),
        )

    def test_silence_is_reported_without_loading_or_calling_the_model(self):
        factory = Mock()
        classifier = DeepfakeClassifier(pipeline_factory=factory)
        silence = DecodedAudio(np.zeros(16_000, dtype=np.float32), 16_000, 1.0)

        with self.assertRaisesRegex(AudioInputError, "only silence"):
            classifier.classify(silence)

        factory.assert_not_called()

    def test_cli_rejects_oversized_file_before_reading_it(self):
        with tempfile.TemporaryDirectory() as directory:
            audio_path = Path(directory) / "oversized.wav"
            audio_path.write_bytes(b"12345")
            with (
                patch("inference.predict.MAX_AUDIO_BYTES", 4),
                patch("sys.stderr", new_callable=StringIO) as stderr,
                patch("inference.predict.analyze_audio_bytes") as analyze,
            ):
                result = predict_audio(str(audio_path))

        self.assertFalse(result)
        self.assertIn("must not exceed", stderr.getvalue())
        analyze.assert_not_called()

    def test_silent_chunks_are_excluded_but_reported(self):
        samples = np.zeros(20 * 16_000, dtype=np.float32)
        samples[10 * 16_000:] = make_decoded_audio(duration=10).samples
        inference_pipeline = Mock(
            return_value=[
                {"label": "real", "score": 0.3},
                {"label": "fake", "score": 0.7},
            ]
        )
        classifier = DeepfakeClassifier(
            pipeline_factory=Mock(return_value=inference_pipeline)
        )

        result = classifier.classify(DecodedAudio(samples, 16_000, 20.0))

        self.assertEqual(result["chunk_predictions"][0]["status"], "silence")
        self.assertIsNone(result["chunk_predictions"][0]["scores"])
        self.assertEqual(inference_pipeline.call_count, 2)


if __name__ == "__main__":
    unittest.main()
