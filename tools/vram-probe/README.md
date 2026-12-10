# vram-probe

Finds out how much video memory Zwift needs with and without its video clips, to decide whether
Tretlager should switch the clips off on small graphics cards. Background: a user with a GTX 1650 Ti
(4 GB) reports that Zwift freezes after 80–90 seconds with *Video Screenshots* on and runs fine with
them off. tinytin's RTX 3050 Ti also has 4 GB and saved clips on 2026-11-25, so it is not clear yet
whether memory is the cause.

Runs on the host (not in the Flatpak), standard library only:

    vram_probe.py log -o run.csv     # one line every 2 s until Ctrl+C: used/total MiB, GPU load,
                                     # NVENC sessions (= clip recording active), largest process
    vram_probe.py fill 1024          # occupy 1 GB on the NVIDIA card until Ctrl+C
    vram_probe.py summary run.csv    # average, peak, samples with NVENC active

The filler's CUDA context takes about 80 MiB on top (tinytin, 2026-11-28: `fill 256` → 338 MiB).

## Measurement plan (tinytin, RTX 3050 Ti 4 GB, on the power supply)

Each run: start the log, start Zwift through Tretlager, ride at least 3 minutes (well past the
80–90 s of the report), press F9 for a clip twice, quit Zwift, stop the log. Note the Zwift
resolution and graphics profile (Zwift's `Log.txt`: `GFX_TIER`/resolution lines).

| Run | Clips | Filler | Question |
|---|---|---|---|
| 1 | off | – | Zwift's own need |
| 2 | on | – | extra need of the recording (difference of the peaks) |
| 3 | on | 512 MiB | does the freeze appear when memory gets tight? |
| 4 | on | 1024 MiB | same, closer to the limit |
| 5 | off | 1024 MiB | control: is it the clips or just less memory? |

If run 3 or 4 freezes and run 5 does not, memory is the cause, and the threshold is roughly
`peak of run 2 + safety margin`. If nothing freezes, the cause is elsewhere (NVENC on Turing
TU117, a leak in the patched sink writer); then ask for Zwift's `Log.txt` and compare.
