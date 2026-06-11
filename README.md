# WSL Sound Check

WSL Sound Check is a small Python tool for testing whether sound playback from WSL2 Ubuntu 24.04 can be heard on the Windows host.

## What it does

The tool generates a short temporary WAV test tone, then tries to play it through several possible playback paths:

1. Linux/WSL audio commands: `paplay`, `pw-play`, `aplay`, and `ffplay`
2. Windows bridge playback: `powershell.exe` using Windows `System.Media.SoundPlayer`

After each attempt, it prints whether the player command was found, whether playback succeeded, and a short error message if it failed. The script waits 5 seconds before starting the next playback attempt so one player does not overlap or mask another. At the end, it summarizes which audio path appears to work.

This helps distinguish between two cases:

- A WSL/Linux audio stack is available, such as WSLg, PulseAudio, or PipeWire.
- Direct WSL audio tools are unavailable, but WSL can still trigger sound on Windows through `powershell.exe`.

## How it works

`wsl_sound_check.py` uses only the Python standard library:

- `wave` and `math` generate a mono 16-bit PCM sine-wave WAV file in a temporary directory.
- `shutil.which` checks whether each playback command exists.
- `subprocess.run` executes each candidate player and captures its output.
- `time.sleep` adds a 5-second pause between playback attempts to keep test sounds from overlapping.
- PowerShell output is decoded defensively so non-UTF-8 Windows error messages do not crash the script.

The temporary WAV file is deleted automatically when the script exits.

## Requirements

- Python 3.10 or newer
- WSL2 Ubuntu or another Linux environment inside WSL
- Optional playback commands: `paplay`, `pw-play`, `aplay`, or `ffplay`
- Optional Windows bridge: `powershell.exe` available from WSL

No third-party Python packages are required.

## Run the sound check

```bash
python3 wsl_sound_check.py
```

If you hear a tone, check the preceding output to see which playback path succeeded. A full run can take about 20 seconds longer because the script waits between playback attempts.

Example successful Windows bridge result:

```text
==> 尝试 PowerShell SoundPlayer: powershell.exe ...
成功: 播放命令执行成功

结论:
Windows PowerShell 播放成功：WSL 到 Windows 的间接播放可用。
```

## Run tests

```bash
python3 -m unittest discover -v
```

The tests cover WAV generation, playback command construction, result summaries, and defensive decoding of non-UTF-8 process output.
