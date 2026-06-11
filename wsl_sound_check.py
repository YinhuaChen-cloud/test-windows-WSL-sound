import math
import shutil
import subprocess
import tempfile
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


DELAY_BETWEEN_ATTEMPTS_SECONDS = 5


@dataclass
class PlaybackAttempt:
    name: str
    command: list[str]


@dataclass
class CommandResult:
    name: str
    success: bool
    detail: str


def make_test_wav(path: Path, duration_seconds: float = 1.0, frequency_hz: int = 880, sample_rate: int = 44100) -> None:
    frame_count = int(duration_seconds * sample_rate)
    amplitude = 16000

    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        for frame_index in range(frame_count):
            sample = int(amplitude * math.sin(2 * math.pi * frequency_hz * frame_index / sample_rate))
            wav_file.writeframesraw(sample.to_bytes(2, byteorder="little", signed=True))


def build_playback_attempts(wav_path: Path) -> list[PlaybackAttempt]:
    wav = str(wav_path)
    ps_command = (
        "Add-Type -AssemblyName System.Windows.Extensions; "
        f"$player = New-Object System.Media.SoundPlayer '{_powershell_single_quote(wav)}'; "
        "$player.Load(); $player.PlaySync()"
    )
    return [
        PlaybackAttempt("paplay", ["paplay", wav]),
        PlaybackAttempt("pw-play", ["pw-play", wav]),
        PlaybackAttempt("aplay", ["aplay", wav]),
        PlaybackAttempt("ffplay", ["ffplay", "-nodisp", "-autoexit", "-loglevel", "error", wav]),
        PlaybackAttempt("PowerShell SoundPlayer", ["powershell.exe", "-NoProfile", "-Command", ps_command]),
    ]


def run_attempt(attempt: PlaybackAttempt) -> CommandResult:
    if shutil.which(attempt.command[0]) is None:
        return CommandResult(attempt.name, False, f"未找到命令: {attempt.command[0]}")

    completed = subprocess.run(attempt.command, capture_output=True, timeout=10, check=False)
    output = _decode_process_output(completed.stderr or completed.stdout).strip()
    if completed.returncode == 0:
        return CommandResult(attempt.name, True, "播放命令执行成功")
    return CommandResult(attempt.name, False, output or f"退出码: {completed.returncode}")


def run_attempts_with_delay(
    attempts: list[PlaybackAttempt],
    runner: Callable[[PlaybackAttempt], CommandResult] = run_attempt,
    sleeper: Callable[[int], None] = time.sleep,
) -> list[CommandResult]:
    results = []
    for index, attempt in enumerate(attempts):
        print(f"==> 尝试 {attempt.name}: {' '.join(attempt.command)}")
        result = runner(attempt)
        results.append(result)
        status = "成功" if result.success else "失败"
        print(f"{status}: {result.detail}\n")
        if index < len(attempts) - 1:
            print(f"等待 {DELAY_BETWEEN_ATTEMPTS_SECONDS} 秒后继续下一个测试，避免播放器声音重叠。\n")
            sleeper(DELAY_BETWEEN_ATTEMPTS_SECONDS)
    return results


def summarize_results(results: list[CommandResult]) -> str:
    linux_success = any(result.success and result.name != "PowerShell SoundPlayer" for result in results)
    powershell_success = any(result.success and result.name == "PowerShell SoundPlayer" for result in results)

    lines = []
    if linux_success:
        lines.append("WSL/Linux 播放器播放成功：WSL 音频链路可能可用。")
    if powershell_success:
        lines.append("Windows PowerShell 播放成功：WSL 到 Windows 的间接播放可用。")
    if linux_success or powershell_success:
        lines.append("如果你刚才听到了提示音，说明对应链路可以让用户听到声音。")
    else:
        lines.extend([
            "所有播放方式都失败。",
            "建议检查 WSLg/PulseAudio/PipeWire 是否可用，或安装 paplay、pw-play、aplay、ffplay。",
            "如果要测试 Windows 桥接，请确认 powershell.exe 可从 WSL 调用。",
        ])
    return "\n".join(lines)


def main() -> int:
    with tempfile.TemporaryDirectory() as temp_dir:
        wav_path = Path(temp_dir) / "wsl-sound-check.wav"
        make_test_wav(wav_path)
        print(f"已生成测试音频: {wav_path}")
        print("将依次尝试播放；如果听到声音，请记下对应播放器。\n")

        results = run_attempts_with_delay(build_playback_attempts(wav_path))

        print("结论:")
        print(summarize_results(results))
        return 0 if any(result.success for result in results) else 1


def _decode_process_output(output: bytes | str) -> str:
    if isinstance(output, str):
        return output
    return output.decode("utf-8", errors="replace")


def _powershell_single_quote(value: str) -> str:
    return value.replace("'", "''")


if __name__ == "__main__":
    raise SystemExit(main())
