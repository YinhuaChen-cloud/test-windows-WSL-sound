import struct
import tempfile
import unittest
import wave
from pathlib import Path

from unittest.mock import patch

from wsl_sound_check import CommandResult, PlaybackAttempt, build_playback_attempts, make_test_wav, run_attempt, run_attempts_with_delay, summarize_results


class WslSoundCheckTest(unittest.TestCase):
    def test_make_test_wav_writes_mono_pcm_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            wav_path = Path(temp_dir) / "tone.wav"

            make_test_wav(wav_path, duration_seconds=0.25, frequency_hz=440, sample_rate=8000)

            with wave.open(str(wav_path), "rb") as wav_file:
                self.assertEqual(wav_file.getnchannels(), 1)
                self.assertEqual(wav_file.getsampwidth(), 2)
                self.assertEqual(wav_file.getframerate(), 8000)
                self.assertEqual(wav_file.getnframes(), 2000)
                first_sample = struct.unpack("<h", wav_file.readframes(1))[0]
                second_sample = struct.unpack("<h", wav_file.readframes(1))[0]

        self.assertEqual(first_sample, 0)
        self.assertGreater(second_sample, 0)

    def test_build_playback_attempts_includes_linux_and_windows_players(self):
        attempts = build_playback_attempts(Path("/tmp/test tone.wav"))

        names = [attempt.name for attempt in attempts]

        self.assertEqual(names[:4], ["paplay", "pw-play", "aplay", "ffplay"])
        self.assertEqual(names[-1], "PowerShell SoundPlayer")
        self.assertEqual(attempts[-1].command[0], "powershell.exe")

    def test_run_attempt_handles_non_utf8_process_output(self):
        completed = subprocess_completed(returncode=1, stderr=b"\xce\xffbroken")

        with patch("shutil.which", return_value="/usr/bin/fake"), patch("subprocess.run", return_value=completed):
            result = run_attempt(PlaybackAttempt("fake", ["fake", "sound.wav"]))

        self.assertFalse(result.success)
        self.assertIn("broken", result.detail)

    def test_run_attempts_with_delay_waits_between_attempts(self):
        attempts = [
            PlaybackAttempt("first", ["first"]),
            PlaybackAttempt("second", ["second"]),
            PlaybackAttempt("third", ["third"]),
        ]
        slept = []

        def fake_runner(attempt):
            return CommandResult(attempt.name, True, "played")

        def fake_sleep(seconds):
            slept.append(seconds)

        with patch("builtins.print"):
            results = run_attempts_with_delay(attempts, fake_runner, fake_sleep)

        self.assertEqual([result.name for result in results], ["first", "second", "third"])
        self.assertEqual(slept, [5, 5])

    def test_summarize_results_reports_powershell_bridge_success(self):
        results = [
            CommandResult("paplay", False, "command not found"),
            CommandResult("PowerShell SoundPlayer", True, "played"),
        ]

        summary = summarize_results(results)

        self.assertIn("Windows PowerShell 播放成功", summary)
        self.assertIn("WSL 到 Windows 的间接播放可用", summary)

    def test_summarize_results_reports_linux_audio_success(self):
        results = [
            CommandResult("paplay", True, "played"),
            CommandResult("PowerShell SoundPlayer", False, "failed"),
        ]

        summary = summarize_results(results)

        self.assertIn("WSL/Linux 播放器播放成功", summary)
        self.assertIn("WSL 音频链路可能可用", summary)

    def test_summarize_results_reports_total_failure_with_suggestions(self):
        results = [
            CommandResult("paplay", False, "command not found"),
            CommandResult("PowerShell SoundPlayer", False, "failed"),
        ]

        summary = summarize_results(results)

        self.assertIn("所有播放方式都失败", summary)
        self.assertIn("paplay", summary)
        self.assertIn("powershell.exe", summary)


def subprocess_completed(returncode, stdout=b"", stderr=b""):
    return type("Completed", (), {"returncode": returncode, "stdout": stdout, "stderr": stderr})()


if __name__ == "__main__":
    unittest.main()
