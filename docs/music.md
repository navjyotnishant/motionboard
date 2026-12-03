# Music (optional): ACE-Step 1.5

Motionboard can make music on your Mac with [ACE-Step 1.5](https://github.com/ACE-Step/ACE-Step-1.5), an open music model under the MIT licence. Use it for an instrumental bed under a promo or an ad, or a full song with vocals from your lyrics. It is optional: Motionboard works the same with your own songs.

Nothing is paid and nothing leaves your Mac. ACE-Step runs on Apple Silicon through its MLX backend.

## Install

`./install.sh` offers it as step 6b. To install it by hand:

```bash
git clone --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git ~/ACE-Step-1.5
cd ~/ACE-Step-1.5 && uv sync
```

| | Size |
| --- | --- |
| Python packages (`uv sync`) | about 1.2 GB |
| Model weights, downloaded on the first `mb music` run | about 16 GB |

`mb setup` lists it as the optional model `acestep`. Set `MB_ACESTEP_DIR` if you install it somewhere else.

## Make music

```bash
# instrumental bed, 22 seconds
mb music --prompt "Cosy Scandinavian lo-fi jazz, warm Rhodes, upright bass, soft brushes, relaxed afternoon" \
  --seconds 22 --bpm 84 --key "D Major" --out beds/coffee.wav

# a song with vocals from lyrics with section tags
mb music --prompt "dark pop ballad, soft piano, warm sub bass, airy female lead" \
  --lyrics-file lyrics.txt --seconds 90 --takes 3 --out song.wav
```

`mb music` starts ACE-Step's local API server when it is not running, waits for the take, saves it, and stops the server again so it holds no memory (`--keep-server` leaves it running for several takes in a row). `--takes` makes up to four takes in one go (`song.wav`, `song-2.wav`, ...). `--seed` repeats a take.

Then start a project with it:

```bash
mb project new --title "Coffee ad" --song beds/coffee.wav --aspect 9:16
```

## Timing

On an M3 Max, a 22 second instrumental took about 3 minutes once the weights were downloaded. The first run downloads the weights and loads them, so it takes longer.

## Memory

The memory guard watches clip renders, not ACE-Step. `mb music` refuses while a clip render is running; pause the queue (`mb queue --pause`) and wait for the current shot first. Do not start clips while ACE-Step is still making a take.

## Write the prompt like a producer's brief

- Genre and sub-genre, mood, the instruments, the production feel.
- For an ad bed: no vocals, a steady pulse, room in the mid range for a voiceover, a clear lift and a clean ending.
- Tempo (`--bpm`) and key (`--key`) when the director needs a pace.
- Never ask for a named, real artist's voice.

Listen to every take before you use it. The report says so, because Motionboard cannot hear it.
