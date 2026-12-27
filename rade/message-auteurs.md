<!-- Message pour les auteurs de RADE, à poster comme « issue » sur github.com/drowe67/radae. Rien n'a été envoyé. -->

**Title:** RADE V2: decoder breaks down with 4 ms path delay; the MPD test actually runs at 2 ms

Hi David and all,

Thank you for RADE V2. In my tests it is far ahead of every low bit rate codec I tried on simulated HF channels. While testing it, I found a problem with long path delays, and a receiver-only fix that looks promising.

### The problem

The MPD test in `doc/v2_test_report.tex` is described as 2 Hz Doppler and 4 ms delay. However, the delay stays at 2 ms:

- `g_mpd.f32` only holds the Doppler samples (G1, G2). `multipath_samples.m` does not store the path delay in the G file.
- The rate Fs channel model takes its delay from `multipath_delay = 0.002` in the `RADAE` constructor (`radae/radae.py`). I could not find any script that sets another value.

So the test changes the fading rate, but not the delay. With a real 4 ms delay, the decoder breaks down.

### How to reproduce

At commit d0ab895:

```
./test/make_g.sh
sed -i 's/multipath_delay = 0.002,/multipath_delay = 0.004,/' radae/radae.py
./test/v2_spot.sh --g_file g_mpd.f32 --EbNodB 10
```

Loss I get with `v2_spot.sh`, changing only the delay:

| Path delay | EbNodB 10, `inference.py` | EbNodB 10, `rx2.py` | EbNodB 100, `inference.py` | EbNodB 100, `rx2.py` |
|---:|---:|---:|---:|---:|
| 2 ms | 0.203 | 0.217 | 0.107 | 0.117 |
| 3 ms | 0.404 | 0.441 | 0.314 | 0.316 |
| 4 ms | 1.612 | 1.114 | 1.588 | 1.100 |

`inference.py` breaks down too, and so does the noise-free case. This points to the decoder rather than to sync or SNR. It fits the training recipe in the README, which uses `h_nc14_mpp_train.c64`, a 2 ms channel.

I made my 2 Hz Doppler file with a Python script instead of Octave, so your numbers may differ slightly.

### Retraining the decoder only

I kept the encoder and the waveform frozen, so the transmitted signal is unchanged. I fine-tuned the decoder for about 75 minutes on a 4-core CPU, with path delays from 0.2 to 5 ms. It also looks 4 latent vectors ahead, which adds 160 ms of delay. It has 1.63 M weights instead of 1.46 M.

Word error rates in %, English / French, using speech recognition on 200 and 120 test sentences. The channel is `ch` from Codec2, followed by your `rx2` receiver code. SNR is in 3 kHz.

| Channel | SNR | RADE V2 | Retrained decoder and modified sync |
|---|---:|---:|---:|
| 4 ms, MPD Doppler | 12 dB | 45.0 / 60.3 | 7.9 / 21.1 |
| 4 ms, MPD Doppler | 6 dB | 52.1 / 66.5 | 11.9 / 29.6 |
| 3 ms, MPP Doppler | 6 dB | 11.3 / 24.5 | 6.5 / 15.7 |
| MPP (2 ms) | 12 dB | 3.3 / 8.1 | 3.2 / 8.9 |
| MPP (2 ms) | 0 dB | 13.8 / 28.7 | 13.4 / 27.5 |
| MPP (2 ms) | -3 dB | 30.7 / 48.5 | 26.7 / 46.0 |
| AWGN | -5 dB | 20.7 / 42.5 | 18.9 / 41.2 |

The only significant loss is 0.9 points, for French on MPP at 12 dB.

The gain on long delays comes from the decoder. At 4 ms and 6 dB, the sync change alone only gives 50.2 / 65.8.

### A smaller point about sync

On these multipath channels, the V2 receiver re-acquired 11 to 71 times in about 30 minutes of continuous speech. Where I logged the cause, it was mostly short-lived frequency jumps, then false end-of-over detections and timing jumps. I made two changes: an end of over must be confirmed by the signal disappearing, and a jump must last 0.5 s instead of 0.1 s. That brought it down to 1 to 5. The effect on word errors is small, and mostly visible at -3 dB on MPP.

### Limits

- Everything is simulated. I have not tried this over the air.
- I have not measured delays above 4 ms with the full receiver.
- My version is a Python prototype that decodes recordings, not a real-time receiver.

### Suggestions

1. Make the path delay an option of `inference.py` and `v2_spot.sh`, so that MPD really runs at 4 ms.
2. Include delays longer than 2 ms in the training channel.

I would be happy to share the retrained weights, the training code and the test bench if they are useful to you. It is quite possible that I missed something, so I would be glad if you could check the 4 ms result on your side.

73,
[name, callsign]
