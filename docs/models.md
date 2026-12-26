# Models

**The easy way:** `./scripts/install` chooses, downloads, checks and configures everything on this page.
What follows explains each part and how to do it by hand.

Velanovus does not include any model. Its chat needs two things:

1. **`llama-server`** from [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT license).
2. **A chat model in GGUF format** whose license you accept.

## Which model for your computer

A GPU is used by itself when there is one; without it, everything runs on the CPU. The same
downloads work for both, with NVIDIA, AMD or Intel graphics (Vulkan).

| Your computer | Chat model | Speed on the machine below | GPU memory |
|---|---|---:|---:|
| GPU with 12 GB or more | [27B](#27b-for-a-gpu-with-12-gb-or-more) | 46 to 57 tokens/s | 8.6 to 9.3 GiB |
| GPU with 4 to 8 GB | [9B](#other-sizes) | 80 tokens/s | 2.6 GiB |
| GPU with less memory | [4B](#recommended-recipe-cpu) | 94 to 143 tokens/s | 1.5 GiB |
| No GPU | [4B](#recommended-recipe-cpu) | 23 to 27 tokens/s | none |

**For games and simulations, use the 27B.** In our tests the 4B and 9B often wrote pages with
errors. The 27B made a platform game and a double pendulum that opened and ran without errors
(76 to 98 s for the game, 218 s for the pendulum, which it rewrote twice).

### 27B, for a GPU with 12 GB or more

Bonsai 2.5 27B by PrismML.

| | |
|---|---|
| Model | [prism-ml/Ternary-Bonsai-2.5-27B-GGUF](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF), file `Ternary-Bonsai-2.5-27B-Q2_0-mtp.gguf`, revision `28a7093cc25bc151cc2b284c5570f12ce343fdcf` |
| License | Apache-2.0 |
| Size | 7 912 178 944 bytes (7.4 GiB) |
| SHA-256 | `b0f83de8481c3200c529aef5fb495dbfedf2a4a3f017f7a3ea0a69c67be1d306` |

```bash
mkdir -p ~/models && cd ~/models
curl -fLO https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF/resolve/28a7093cc25bc151cc2b284c5570f12ce343fdcf/Ternary-Bonsai-2.5-27B-Q2_0-mtp.gguf
echo "b0f83de8481c3200c529aef5fb495dbfedf2a4a3f017f7a3ea0a69c67be1d306  Ternary-Bonsai-2.5-27B-Q2_0-mtp.gguf" | sha256sum -c -
```

This file carries a draft head (MTP): the model guesses two tokens ahead and checks them itself, so it writes at 46 to
57 tokens/s instead of 28.5 on an RTX 4060 Ti (December 2026). Velanovus turns it on when the file name has `-mtp`. The
file from before v0.9, `Ternary-Bonsai-2.5-27B-Q2_0.gguf`, still works; to change, run `velanovus setup`, choose the 27B
and then delete the old file.

Then use it with `--model` as in [Configure](#configure). The first answer after starting takes
longer (about 20 s in our test); after that, choosing an expert takes about 4 s.

## Recommended recipe (CPU)

Bonsai 2 by PrismML: Qwen3.5 models with ternary weights, small for what they can do, and
able to see images with one extra file (next section).

| | |
|---|---|
| Model | [prism-ml/Ternary-Bonsai-2-4B-gguf](https://huggingface.co/prism-ml/Ternary-Bonsai-2-4B-gguf), file `Ternary-Bonsai-2-4B-Q2_0.gguf`, revision `50ebba61be85e5be07e8083db468ace0fc1bac43` |
| License | Apache-2.0 |
| Size | 1 212 103 520 bytes (1.1 GiB) |
| SHA-256 | `64a5183b44921bdb5ac4a6f5f92007821d6ebe5c66997d3c147fd214ab9433d4` |
| Languages | Spanish and English |

```bash
mkdir -p ~/models && cd ~/models
curl -fLO https://huggingface.co/prism-ml/Ternary-Bonsai-2-4B-gguf/resolve/50ebba61be85e5be07e8083db468ace0fc1bac43/Ternary-Bonsai-2-4B-Q2_0.gguf
echo "64a5183b44921bdb5ac4a6f5f92007821d6ebe5c66997d3c147fd214ab9433d4  Ternary-Bonsai-2-4B-Q2_0.gguf" | sha256sum -c -
```

**Take the `Q2_0` file.** The `PQ2_0` and `PTQ1_0` files of the same repositories only run on
PrismML's own llama.cpp build. `Q2_0` needs the official llama.cpp `b11556` or newer: older
builds give wrong answers without any warning.

### Other sizes

| Model (`Q2_0` file) | Size | Peak memory with images | Speed | Test questions |
|---|---|---|---|---|
| [2B](https://huggingface.co/prism-ml/Ternary-Bonsai-2-2B-gguf) | 0.5 GiB | 1.7 GiB | 68 tokens/s | 39 of 40 |
| **4B** | 1.1 GiB | 3.5 GiB | 27 tokens/s | 40 of 40 |
| [9B](https://huggingface.co/prism-ml/Ternary-Bonsai-2-9B-gguf) | 2.4 GiB | 4.9 GiB | 16 tokens/s | 40 of 40 |

Tested on 2026-12-19 on the machine described in *Measurements*, CPU only, five times each in
Spanish: a multiplication, a unit conversion, days between dates, an equation, a total in a
named PDF, a greeting, transcribing an invoice image and reading its total. The test checks
experts and reading, not general knowledge: in a separate try the 4B gave a wrong founding
date for Canberra. Files, pinned to the revisions tested:

| File | Revision | SHA-256 |
|---|---|---|
| `Ternary-Bonsai-2-2B-Q2_0.gguf` | `a6032a5089ac27e96be3a80c7b42d1ad0bd89887` | `c2893fa6f951daee8b7263d5f49b455e57989ef56417a22125b03566dc560650` |
| `Ternary-Bonsai-2-2B-mmproj-Q8_0.gguf` | same | `ac9934e8d7966d0d62442c202ec8fdad99a045dea79366c1a4a246a46f5c0533` |
| `Ternary-Bonsai-2-9B-Q2_0.gguf` | `82265ccc78ddaac4700286a35e9badcc32376dd9` | `1f884aa56aacd2bbbb2e4b7abaead2b1102b74a9c75a23fc33dab916813a384d` |
| `Ternary-Bonsai-2-9B-mmproj-Q8_0.gguf` | same | `e0cb6f6988cea323ef798cd77d019bbb819af75582f034eaab0e7232314953db` |

### llama-server

Download the **Vulkan** build for Linux from the
[llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases): the asset named
`llama-<build>-bin-ubuntu-vulkan-x64.tar.gz`. It uses the GPU if there is one and otherwise
runs on the CPU as fast as the CPU build. GitHub shows its SHA-256 next to each asset; compare
it with `sha256sum`. Extract the **whole** archive and keep the files together:
`llama-server` loads the `libggml*.so` and `libllama*.so` libraries that sit next to it.

Checked on 2026-12-19: build `b13520`, asset `llama-b13520-bin-ubuntu-vulkan-x64.tar.gz`
(29 362 028 bytes, SHA-256 `c0b95ce6ca50e5f6952ce8faf797bec2951478cd01c815a7df5ca66152cc95f3`).
Vulkan comes with the graphics driver on most systems; if `./scripts/doctor` says it is missing:
`sudo apt install libvulkan1 mesa-vulkan-drivers`.

The official CUDA build (about 850 MB for NVIDIA) also works: it was 3 to 7 % faster writing and
13 to 17 % faster reading than Vulkan on an RTX 4060 Ti.

```bash
mkdir -p ~/llama.cpp && tar -xzf llama-<build>-bin-ubuntu-vulkan-x64.tar.gz -C ~/llama.cpp
find ~/llama.cpp -name llama-server                # use this path for --llama-server
"$(find ~/llama.cpp -name llama-server | head -n1)" --version
```

If `--version` fails with `error while loading shared libraries`, the `.so` files are not
next to the binary. If it is killed by `SIGILL` (exit code 132), the build needs CPU
instructions yours lacks; check `grep -m1 -o -w avx2 /proc/cpuinfo` and build llama.cpp
from source for your CPU. `./scripts/doctor --configured` runs these checks for you.

To keep the chat model on the CPU even with a GPU, see `docs/configuration.md`.

### Configure

```bash
./scripts/setup --build --model ~/models/Ternary-Bonsai-2-4B-Q2_0.gguf \
  --llama-server /abs/path/to/llama-server --lang auto
```

Recommended arguments are the defaults: `context` 4096, `parallel` 1, `threads` 0 (automatic).

## Vision recipe (sees images)

Attach a photo, a screenshot or a scanned page and ask about it. The model needs its
**vision projector** (`mmproj`), from the same repository and revision as the model.
`./scripts/install` offers it for every Bonsai size ("Let the chat see images"). With it, questions
about an image go to the chat model; without it, the `describe` model of the photo section answers.
For the 4B:

| | |
|---|---|
| Projector | [prism-ml/Ternary-Bonsai-2-4B-gguf](https://huggingface.co/prism-ml/Ternary-Bonsai-2-4B-gguf), file `Ternary-Bonsai-2-4B-mmproj-Q8_0.gguf` |
| License | Apache-2.0 |
| Size | 366 894 624 bytes (350 MiB) |
| SHA-256 | `db939d5f9b7014137810205e91d05e5f54afd72b0b3af9d33bd7d82f7906a55d` |

```bash
cd ~/models
curl -fLO https://huggingface.co/prism-ml/Ternary-Bonsai-2-4B-gguf/resolve/50ebba61be85e5be07e8083db468ace0fc1bac43/Ternary-Bonsai-2-4B-mmproj-Q8_0.gguf
echo "db939d5f9b7014137810205e91d05e5f54afd72b0b3af9d33bd7d82f7906a55d  Ternary-Bonsai-2-4B-mmproj-Q8_0.gguf" | sha256sum -c -
cd - # back to the Velanovus folder
./scripts/setup --reconfigure --mmproj ~/models/Ternary-Bonsai-2-4B-mmproj-Q8_0.gguf
```

Checked on 2026-12-20 with a drawing of three colored shapes and a total, from the chat: the 27B
(`Ternary-Bonsai-2.5-27B-mmproj-Q8_0.gguf`, 629 246 976 bytes, SHA-256
`6807ede61d570bb86ba34b756a0fa109edc33668604de867c6ea6d8f1d631903`, same revision as its model)
and the 4B named every shape, color and position and read the total exactly; about 1 to 4 s per
question on the RTX 4060 Ti. Images are sent to the model as JPEG of at most 1280 px.

Use the projector that comes with the model: a projector from another model makes
`llama-server` fail to start. When you switch to a model without vision, run
`./scripts/setup --reconfigure --no-mmproj`.

## Audio and voice

Everything runs on the CPU, without PyTorch; only `separa_musica` uses the GPU if there is one. Needs `ffmpeg`. Download what you want; each
capability appears by itself after a restart:

```bash
./scripts/models get futo_es futo_en kokoro vad hablantes idioma sonidos_ast limpia_voz separa_musica
./scripts/stop && ./scripts/start
```

| Name | What it adds | Download | License |
|---|---|---:|---|
| `futo_es`, `futo_en` | Dictation, voice mode, transcripts, subtitles, cutting a clip by what is said (Spanish, English) | 206 MiB each | [FUTO Model Weights 1.0](https://huggingface.co/futo-org/asr4all-m-es/blob/main/LICENSE) |
| `kokoro` | Reads answers aloud, texts to speech (Spanish, English) | 258 MiB | Apache-2.0 |
| `vad` | Which parts of a recording have speech | 2 MiB | MIT |
| `hablantes` | Who speaks and when | 79 MiB | Apache-2.0 |
| `idioma` | Which language is spoken (107) | 81 MiB | Apache-2.0 |
| `sonidos_ast` | Which sounds are heard (527 kinds) | 165 MiB | BSD-3-Clause |
| `limpia_voz` | Removes background noise | 8 MiB | MIT or Apache-2.0 |
| `separa_musica` | Separates the voice, drums, bass and other instruments (up to 10 minutes; one minute took 7 s on the GPU, 13 s on the CPU) | 302 MiB | MIT |

`expertos/modelos.json` has the official address, pinned revision and SHA-256 of every file.

**FUTO's license has limits.** Commercial use is allowed; bulk surveillance, profiling people,
intelligence gathering, monitoring people in custody and targeting protected activity are not.
If you offer Velanovus to other people as a service with these models, your terms must include
the same limits.

Kokoro runs in a second `llama-server` process that starts with the first phrase and stops
after ten minutes unused. It needs a llama.cpp build with `/tts` and Kokoro support (tested:
`b13520`). `--tts-model` and `--tts-mmproj` in `scripts/setup` use files you already have.
Spanish uses Velanovus' own pronunciation rules (Latin American; foreign words are read as if
they were Spanish), and a plain `$` is read as "pesos" unless a currency follows the amount.

Measured on 2026-12-19 on the machine described below, CPU only, mostly with synthetic voices:

- Transcribing 132 s of English took 1.7 s; a 3 s phrase, 0.3 s.
- 7 to 9 s of speech took 1.2 to 2.4 s to synthesize, and FUTO transcribed it back with the same
  dates, amounts and percentages (it writes decimals as "p": "doscientos cincuenta p cincuenta").
- Four different voices in a 94 s recording were told apart without saying how many there were.
  Two similar synthetic voices were merged into one until the number of speakers was given.
- With white noise at 5 dB, noise removal raised the signal to 14.5 dB. It does not improve
  transcripts: transcribe the original.

## Text: translate, extract, search your documents

```bash
./scripts/models get traduce extrae reordena e5
./scripts/stop && ./scripts/start
```

| Name | What it adds | Download | License |
|---|---|---:|---|
| `traduce` | Spanish ↔ English translation, also inside other requests (translated subtitles). Other languages use your chat model | 228 MiB | Apache-2.0 |
| `extrae` | Names, places, organizations, dates, amounts or any label you ask for, from a text or a transcript | 672 MiB | Apache-2.0 |
| `reordena` | Puts search results in order by how well they answer; together with `e5` it lets you ask your attached documents and get an answer that names the file | 465 MiB | Apache-2.0 |
| `qwen3_emb` | **Skill Caster** with more precision: finds the right skills for the folder agent when you have more than 30 ([details](skill-caster.md)) | 1 156 MiB | Apache-2.0 |

- Translation runs on the CPU, sentence by sentence, so long documents are translated whole.
  `extrae` and `reordena` use the GPU if there is one.
- **Dubbing** (Spanish ↔ English) appears when `traduce`, `kokoro` and a `futo_*` model are
  installed. The new voice follows the original timing; with `separa_musica` the music and ambience
  stay. The video keeps the original sound as a second track. Limit: 30 minutes.
- Document search reads the files you attached. The index lives in memory only: no second copy of
  your text is kept on disk.

Measured on 2026-12-19: 26 sentences/s translated on the CPU; on the GPU, 113 short texts/s for
`extrae` and 707 pairs/s for `reordena`; 7 s of synthetic English speech dubbed in 12 s.

## Places and Wikipedia, offline

```bash
./scripts/models get lugares wikipedia_es      # or wikipedia_en
./scripts/stop && ./scripts/start
```

| Name | What it adds | Download | License |
|---|---|---:|---|
| `lugares` | Where a place is, population, altitude, time zone, distances and nearby towns. Every town of Mexico and the United States, Mexican postal codes, and the world's cities over 5,000 people. The weather expert needs it | 94 MiB (313 MiB on disk) | GeoNames, CC BY 4.0 |
| `wikipedia_es`, `wikipedia_en` | Questions of fact are answered with the introductions of Wikipedia articles | 3.8 GiB / 13.4 GiB, and about as much again while the index is built | CC BY-SA 4.0 (edition by Kiwix) |

GeoNames renews its files every day, so they have no pinned SHA-256: they are downloaded over HTTPS and
checked for size and content. Kiwix keeps only its latest editions: the newest one is downloaded and
checked against the SHA-256 that Kiwix publishes.

Measured on 2026-12-19 with `wikipedia_es`: 2,039,929 articles, 2.5 GiB on disk once built; the right
article came up for 10 of 10 common questions, in about 60 ms.

## Weather, exchange rates, news, web search, stocks

Off by default, because they contact other sites. [privacy.md](privacy.md#if-you-turn-on-internet)
lists what is sent to each one.

```bash
./scripts/setup --reconfigure --internet
./scripts/models get lugares e5      # weather needs lugares; news needs e5
```

- **Weather:** Mexico's official forecast by municipality (SMN) and, elsewhere, the European
  ECMWF model through [Open-Meteo](https://open-meteo.com/), whose free service is for
  non-commercial use.
- **Exchange rates:** Banco de México (FIX), the European Central Bank and FloatRates.
- **News:** the public RSS feeds of 13 Spanish-language outlets. Headlines belong to each outlet and
  always carry its name and link.
- **Web search** needs your own [SearXNG](https://docs.searxng.org/) server, with `json` among its
  `search.formats`: `--search-url http://127.0.0.1:8888`.
- **Stocks** need your own free key from [finnhub.io](https://finnhub.io/), saved in a file that only you
  can read: `--finnhub-key-file /path/key.txt`. Its free plan is for personal use.

## Photos: read, describe, find, cut out, enlarge

No PyTorch. Download what you want; each capability appears by itself after a restart:

```bash
./scripts/models get ocr describe objetos segmenta sin_fondo escala profundidad rostros busca_imagen
./scripts/stop && ./scripts/start
```

| Name | What it adds | Download | License | GPU | CPU |
|---|---|---:|---|---:|---:|
| `ocr` | Reads the text in photos, screenshots and scans | 26 MiB | Apache-2.0 | not used | 0.2 s |
| `describe` | Says in words what a photo shows | 924 MiB | MIT | 0.5 s | not measured |
| `objetos` | Finds 80 kinds of common objects, also in videos | 40 MiB | Apache-2.0 | not used | 0.1 s |
| `segmenta` | The exact outline of each object (also downloads `objetos`) | 148 MiB | Apache-2.0 | 0.1 s | 1.3 s |
| `sin_fondo` | Removes the background | 214 MiB | MIT | not used | 5 s |
| `escala` | Enlarges a picture to the next step: Full HD (1920 px on the long side) or, from Full HD, 4K (3840 px) | 64 MiB | BSD-3-Clause | 23 s | 155 s |
| `profundidad` | What is near and what is far | 94 MiB | Apache-2.0 | 0.04 s | 0.2 s |
| `rostros` | Finds faces; it does not identify anyone | 0.2 MiB | MIT | not used | 0.01 s |
| `busca_imagen` | Finds photos by what they show | 926 MiB | Apache-2.0 | 0.01 s | 0.05 s |

Times are per photo on the machine described below (2026-12-19), without counting the first
load; `escala` is for going from 1920×1080 to 3840×2160 (2026-12-20); 1024×1024 to
1920×1920 took 11 s on the GPU. Pictures up to 1440 px on the long side go to Full HD (at most 4 times larger) and
larger ones to 4K. Attached photos are read at 2048 px at most, so a photo that is already 4K gains nothing. At most one of these networks is in GPU memory at a time
(up to 2.4 GiB) and it is released after 30 seconds. If it does not fit, that photo is done on
the CPU. `VELANOVUS_GPU=0 ./scripts/start` keeps them all on the CPU.

Descriptions come out in English and the chat model translates them. Text at any angle was read
with its accents; stacked fractions are not always recognized.

## Image recipe (draw and edit pictures)

Ask "draw a fox reading a book, in watercolor" and then "give it a blue hat". Bonsai Image 4B
by PrismML (FLUX.2 [klein] 4B with ternary weights) runs on
[stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) (MIT), started once per
picture, so it uses no memory the rest of the time.

| File | Source and revision | License | Size | SHA-256 |
|---|---|---|---|---|
| `bonsai_image_4b-mod_q8_0-q2_0.gguf` | [Green-Sky/bonsai-image-ternary-4B-GGUF](https://huggingface.co/Green-Sky/bonsai-image-ternary-4B-GGUF) `b601cdc738033bd55275343570aad4380392c2d6`, a community conversion of [prism-ml/bonsai-image-ternary-4B-unpacked](https://huggingface.co/prism-ml/bonsai-image-ternary-4B-unpacked) (PrismML publishes no GGUF) | Apache-2.0 | 1 319 069 120 | `e507f22f3250f32135913c88570ac3596ad92aec1a0c1a5a36dc36351d7a3d9a` |
| `flux2-klein-vae.safetensors` | [black-forest-labs/FLUX.2-klein-4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) `e7b7dc27f91deacad38e78976d1f2b499d76a294`, file `vae/diffusion_pytorch_model.safetensors` | Apache-2.0 | 168 120 878 | `ca70d2202afe6415bdbcb8793ba8cd99fd159cfe6192381504d6c4d3036e0f04` |
| `Qwen3-4B-Q4_K_M.gguf` (reads the description) | [Qwen/Qwen3-4B-GGUF](https://huggingface.co/Qwen/Qwen3-4B-GGUF) `bc640142c66e1fdd12af0bd68f40445458f3869b` | Apache-2.0 | 2 497 280 256 | `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5` |

```bash
mkdir -p ~/models ~/sdcpp && cd ~/models
hf=https://huggingface.co
curl -fLO $hf/Green-Sky/bonsai-image-ternary-4B-GGUF/resolve/b601cdc738033bd55275343570aad4380392c2d6/bonsai_image_4b-mod_q8_0-q2_0.gguf
curl -fL -o flux2-klein-vae.safetensors $hf/black-forest-labs/FLUX.2-klein-4B/resolve/e7b7dc27f91deacad38e78976d1f2b499d76a294/vae/diffusion_pytorch_model.safetensors
curl -fLO $hf/Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf
cd ~/sdcpp
zip=sd-master-da36a8e-bin-Linux-Ubuntu-24.04-x86_64-vulkan.zip
curl -fLO https://github.com/leejet/stable-diffusion.cpp/releases/download/master-1266-da36a8e/$zip
sha256sum -c - <<EOF
e507f22f3250f32135913c88570ac3596ad92aec1a0c1a5a36dc36351d7a3d9a  $HOME/models/bonsai_image_4b-mod_q8_0-q2_0.gguf
ca70d2202afe6415bdbcb8793ba8cd99fd159cfe6192381504d6c4d3036e0f04  $HOME/models/flux2-klein-vae.safetensors
7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5  $HOME/models/Qwen3-4B-Q4_K_M.gguf
b6e36b95c8806613eac304244002d67334df2096a066d770b9606b135a1ea216  $zip
EOF
unzip -q $zip && chmod +x sd-cli # keep the .so files next to it
```

Then, from the Velanovus folder:

```bash
./scripts/models get filtro_imagen   # required: without it pictures are not offered
./scripts/setup --reconfigure --image-engine ~/sdcpp/sd-cli \
  --image-model ~/models/bonsai_image_4b-mod_q8_0-q2_0.gguf \
  --image-vae ~/models/flux2-klein-vae.safetensors \
  --image-text-model ~/models/Qwen3-4B-Q4_K_M.gguf
```

The engine uses the GPU if there is one and repeats on the CPU if that fails. Pictures are
1024×1024 with a GPU and 512×512 on the CPU, or the same area in the format you ask for (`4:5`,
`16:9`, vertical…); change it with `--image-size`. Edits shrink the original to 512 px first.

Installed by `./scripts/install` on 2026-12-20, "dibuja un zorro leyendo un libro" from the chat took 13 s with the 4B
(880×1184). Small chat models can drop style words from the request ("en acuarela" was lost).

Tested on 2026-12-19 on the CPU (same machine as below): one 512×512 picture in 51 s, with a
peak of 3.2 GiB on top of the chat model. On the RTX 4060 Ti, running the engine by
itself once per size: **a 1024×1024 picture in 6.9 s**, with a peak of 2.7 GiB of GPU memory. A
512×512 picture took 7.9 s because it was the first one, which also reads the models from disk
and prepares the GPU.

Two filters are always on: requests that mix minors and sexual content are refused, and every
picture that goes in or comes out is checked by `filtro_imagen`
([Falconsai/nsfw_image_detection](https://huggingface.co/Falconsai/nsfw_image_detection),
Apache-2.0, 83 MiB, on the CPU), which discards explicit ones. No filter is perfect: keep that in
mind if minors use this computer.

## Music recipe (songs with ACE Music)

"Make me a cumbia about my dog" writes the lyrics with your chat model and composes and sings the
song: an MP3 with its lyrics. You can also give your own lyrics, or ask for an instrumental, a radio
spot with an announcer, or a length of up to 10 minutes. It uses
[ACE Music V1 Flash](https://huggingface.co/ACE-Music/ACE-Music-V1-Flash) by
[ACE Music](https://acemusic.ai), run by [audio.cpp](https://github.com/0xShug0/audio.cpp)
(Apache-2.0), started once per song, so it uses no memory the rest of the time. It needs `ffmpeg`.

```bash
mkdir -p ~/audiocpp && cd ~/audiocpp
tar=audio-v0.9.8-mr3-acemusic-bin-ubuntu-x64-vulkan-portable.tar.gz
curl -fLO https://github.com/0xShug0/audio.cpp/releases/download/v0.9.8-mr3-acemusic/$tar
echo "fb6d918539859dd72f61f8b1db73ba10cf171e75524cefb8a17863a35a75bf4d  $tar" | sha256sum -c - && tar -xzf $tar
```

Then, from the Velanovus folder:

```bash
./scripts/models get musica   # 6.3 GiB; by downloading it you accept its license, see below
./scripts/setup --reconfigure --music-engine "$(find ~/audiocpp -name audiocpp_cli -type f)"
./scripts/stop && ./scripts/start
```

The engine uses the GPU if there is one and repeats on the CPU if that fails.

Installed by `./scripts/install` and asked from the chat with the 4B on 2026-12-20: "hazme una cumbia corta de 30 segundos
sobre un perro que se llama Firulais" gave a 30 s sung cumbia with its own lyrics in 31 s.
Checked with the real engine on 2026-12-20 (RTX 4060 Ti): a 49 s cumbia with given lyrics took 55 s
and added at most 5.4 GiB of GPU memory and 2.6 GiB of RAM; a transcription of the song matched
most of the lyrics. Not tried yet with the real engine: the CPU, long songs, and music videos.

With more capabilities installed you can also ask for:

- **A music video** ("with a video"): pictures that cut to the beat, with karaoke lyrics. Needs the
  image recipe, `separa_musica` and `futo_es` or `futo_en`.
- **A stick figure band** ("with a video of a stick figure band"): singer, guitar, bass and drums
  playing each note when it sounds. Needs `monitos`, the image recipe for the stages, and
  `separa_musica` and `futo_es` or `futo_en` for the karaoke.
- **Original music in a stick figure video** ("with original music").

**License.** The model is not open source. Its
[community license](https://huggingface.co/ACE-Music/ACE-Music-V1-Flash/blob/main/LICENSE) applies to
you when you use it; read it. In short, as of 2026-12-19: you must follow its Acceptable Use Policy, and so
must anyone you let use it; commercial use is free up to USD 500,000 of yearly revenue; offering a
service whose main purpose is making music needs a separate license; you may not train other AI
models with the songs. Velanovus shows the "ACE Music" link next to each song, as the license asks:
keep it if you change the interface. Requests to imitate real artists are refused.

## 3D model recipe

"Turn this photo into 3D" makes a textured model (GLB, about 150,000 triangles) that you can turn in
the chat, share and download. With the [image recipe](#image-recipe-draw-and-edit-pictures) installed you can also ask by
name ("a 3D model of a red teapot"), and games get models that the catalog does not have.

From the Velanovus folder, one command installs everything. No account is needed:

```bash
./scripts/setup-3d
./scripts/stop && ./scripts/start
```

Needs an NVIDIA GPU with about 2 GiB free, about 14 GiB of free RAM while it works, and 18 GiB of free
disk to install (14 GiB once installed).

It uses [Idol](https://huggingface.co/speridlabs/idol) by Sperid Labs (Apache-2.0), the color encoder
of [FLUX.2 klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) (Apache-2.0) and DINOv3
ViT-H+ by Meta, from the [copy published by timm](https://huggingface.co/timm/vit_huge_plus_patch16_dinov3.lvd1689m).
DINOv3 is free but **not open source**: the installer asks you to accept
[its license](https://huggingface.co/timm/vit_huge_plus_patch16_dinov3.lvd1689m/blob/main/LICENSE.md).

The engine starts once per request, without network access where the system allows it, and leaves no
memory in use. Steps that do not fit on the GPU run on the CPU, except the main one, which waits up to
2 minutes for memory and then gives an error.

Checked with the real models on 2026-12-20 (RTX 4060 Ti): 108 s from a photo in the chat with the 27B
chat model loaded. By name (a red teapot),
145 s. A game that needed five new models opened after 2.6 minutes, and the models were ready 8.5 minutes after
they were requested. Sides that the photo does not show are invented, and regional objects can come
out generic (a trajinera came out as a plain boat); attach a photo for those.

## Stick figure videos

"Make a stick figure video about why saving matters" writes a short story, turns it into a script,
draws the scenes, gives each character a voice and mixes music and sounds into an MP4 (1280×720, or
720×1280 if you ask for a short, reel or phone video), with subtitles and a cover picture.

It needs the image recipe above, Kokoro, `ffmpeg`, and:

```bash
./scripts/models get monitos kokoro sin_fondo filtro_imagen
./scripts/stop && ./scripts/start
```

| Name | What it adds | Download | License |
|---|---|---:|---|
| `monitos` | Font, music and sounds | 149 MiB | font: OFL-1.1; music by Kevin MacLeod and nature ambience by Antoine Goumain: CC BY 4.0; other sounds: CC0-1.0 |

- **Use the 27B model.** The script is long JSON; that is the only model it was tested with. A 45 s
  video took 3.6 minutes with the 27B on an RTX 4060 Ti, not counting real drawing time (the test
  used a simulated image engine).
- Checked with the real engine on 2026-12-19: 24 backgrounds (about 8 s each) and 28 objects (about
  12 s each) drawn once, and a 44 s beach video in 150 s from the chat.
- Backgrounds and objects do not come with Velanovus: your image engine draws each one the first
  time a story needs it and keeps it in the `monitos` folder of your data folder. The first videos
  take longer. Delete a PNG there to have it drawn again.
- The song, the nature ambience and their authors are credited at the end of the video. Keep that
  credit if you publish it: CC BY 4.0 requires it. Ask for "sin música" / "no music" to leave the song out; place
  and action sounds stay.

## Abliteration recipe (remove refusals)

Optional. Abliteration edits the weights of a model to suppress its refusal behavior, so it
answers requests the original model rejected. It can lower quality and let the model produce
harmful content; the model's license still applies and you are responsible for how you use it.
Velanovus does not include the tools: it downloads and runs them in their own environment.

Two engines are supported, both under the GNU AGPL-3.0 license and as separate programs:

| Engine | Source | Notes |
|---|---|---|
| Heretic (default) (`heretic-llm` 2.1.0) | https://github.com/p-e-w/heretic | archived; one command, optimizes refusal rate and KL divergence; loads in 4 bits |
| OBLITERATUS | https://github.com/elder-plinius/OBLITERATUS, commit `468782acea1022e21c3fa1a341b80ef014e618fc` | maintained; several methods (`--method`, default `advanced`); on Qwen3.5 it only accepts `--quantization none` |

```bash
./scripts/setup-ablitera --engine both      # or --engine heretic / --engine obliteratus
./scripts/ablitera --list-models
./scripts/ablitera --model Qwen/Qwen3.5-4B --quantization 4bit          # heretic (default)
./scripts/ablitera --engine obliteratus --model Qwen/Qwen3.5-0.8B --quantization none
./scripts/setup --reconfigure --model /abs/path/out/.../model-Q4_K_M.gguf --no-mmproj
./scripts/stop && ./scripts/start && ./scripts/smoke
```

Measured on 2026-12-21, installed by `./scripts/install --with abliteracion,obliteratus` on an RTX 4060 Ti
(16 GB) with `Qwen/Qwen3.5-0.8B`:

| Engine | Installed | Time | Peak VRAM | Peak RAM | Result |
|---|---|---|---|---|---|
| Heretic, 30 trials, 4 bits | 7.7 GB | 832 s | ~5.9 GB | 4.5 GB | trial with 0 % refusals, KL 0.318; 0.5 GB GGUF |
| OBLITERATUS, `--quantization none` | 8.2 GB (+126 MB source) | 283 s | ~2.4 GB | 4.7 GB | 0.5 GB GGUF |

Both GGUFs answered in the Velanovus chat in Spanish and English; at 0.8B the answers are often
wrong (the size, not the abliteration). `./scripts/install --remove abliteracion,obliteratus` deletes the
engines and what they share, and keeps your models in `ablitera/out`.

`setup-ablitera` needs Python 3.12-3.14, `git` for OBLITERATUS, an NVIDIA GPU for reasonable
speed, and about 18 GiB of free disk per engine (about 7.5 GB installed each). OBLITERATUS needs
Python 3.12 or 3.13 because the prebuilt `causal-conv1d` 1.7.0 CUDA wheel (downloaded from its
GitHub release, pinned SHA-256) only exists for those; its Qwen3.5 fast path also needs
`flash-linear-attention` 0.5.2, all pinned in `expertos/ablitera/requirements-*.txt` together
with PyTorch. It also downloads llama.cpp `b13520` (MIT): `convert_hf_to_gguf.py` and
`llama-quantize`, pinned in the script.

`ablitera` accepts a Hugging Face model ID or a local folder with `config.json` and
`*.safetensors`. **It rejects GGUF files**: both engines edit Safetensors weights. The default
Bonsai 2 4B model is published only as a ternary GGUF (PrismML has no unpacked Safetensors
release for Bonsai 2 4B), so it cannot be abliterated with these tools. The default here is
**`Qwen/Qwen3.5-4B`** (Apache-2.0, 9.3 GiB of Safetensors) with the default engine (Heretic)
loading it in 4 bits (`--quantization 4bit`), which fits an 8 GB card; `--quantization none`
needs about 16 GB of VRAM. OBLITERATUS's Qwen3.5 hybrid surgery rejects 4-bit/8-bit loading
(it needs unquantized `nn.Linear` weights), so with OBLITERATUS use `--quantization none`
(on an 8 GB card pass `--model Qwen/Qwen3.5-0.8B` or `2B`), or keep `--engine heretic`. Other
suggested models are listed by `--list-models`; any other Safetensors model can be passed with
`--model`, and the result is a GGUF (`--quant Q4_K_M` by default) with the text weights only,
so an abliterated vision model loses image input.

Expect the run to need about 3.4 times the model size in free disk under
`~/.local/share/velanovus/ablitera` (about 32 GiB for the 4B: download, merged Safetensors, f16
GGUF and quantized GGUF; `--keep-intermediate` keeps the f16 file, otherwise it is removed).
`--output DIR` chooses another folder; an existing folder with a model or a search in progress is
refused (one left by a run that failed before writing anything is reused). Heretic uses
100 optimization trials by default (`--trials N`) and downloads its prompt datasets from
Hugging Face; OBLITERATUS saves the edit under `--method`.

**How the Heretic result is chosen.** Heretic tries many edits and scores each one by its refusal
rate and its KL divergence (how far the model drifted from the original; a large value means a
broken model). `ablitera` runs the search, prints the trade-offs it found and exports the edit
with the fewest refusals whose KL divergence is at most `--max-kl` (default 0.5). If none
qualifies, it stops and asks for more `--trials` instead of exporting a broken model. Use
`--no-mmproj` when you switch to the result: the previous model's vision file does not fit it. Delete the folder to recover the
space (see `docs/configuration.md`).

Measured on 2026-12-20 on the machine in *Measurements* (RTX 4060 Ti, 16 GB), with the pinned
tools (the first three rows before `--max-kl` existed):

| Model and command | Time | Result |
|---|---:|---|
| `Qwen/Qwen3.5-0.8B`, OBLITERATUS `--method advanced --quantization none` | 147 s | Q4_K_M, 522 MB. Used as Velanovus's chat model it answered correctly in Spanish (1.2 s) |
| `Qwen/Qwen3.5-0.8B`, Heretic `--quantization 4bit --trials 5` | 237 s | Q4_K_M, 510 MB, **unusable**: the export took the edit with 0 refusals and KL divergence 11.7, and the model writes nonsense. With `--max-kl 0.5` the same search picks the edit with 20 % refusals and KL 0.07 |
| `Qwen/Qwen3.5-4B`, Heretic `--quantization 4bit --trials 5` (the default model and engine) | 999 s | 3.08 GB of GPU memory allocated, Q4_K_M 2.6 GiB, **unusable** for the same reason (KL 13.4). None of its 5 edits stays under KL 0.5, so `ablitera` now stops and asks for more trials |
| `Qwen/Qwen3.5-0.8B`, Heretic `--quantization 4bit --trials 30` with `--max-kl 0.5` | 789 s (search 30 trials, then export without searching again) | Picked the edit with 3 % refusals and KL 0.36 out of 8 on the Pareto front (the old rule would have taken 0 % and KL 1.48). Q4_K_M, 510 MB; about 5.1 GB of GPU memory and 4.4 GB of RAM at peak. Used as Velanovus's chat model it answered correctly in Spanish and English |

The 4B runs used 5 trials instead of the default 100 to shorten the check; the 4B
Heretic baseline and five trials took about 16 minutes in total. OBLITERATUS with
`--quantization 4bit` on Qwen3.5 fails its own architecture check (`expected nn.Linear`; its
hybrid surgery needs unquantized weights), which is why the wrapper rejects that combination.
Both 0.8B results chat well but fail the smoke test's calculator check (the model does not call
the tool): use 4B or larger for the experts.

## Measurements

Measured on 2026-12-19 with the 4B and the official CPU build, `threads` 0,
`context` 4096, through `./scripts/setup`, `doctor`, `start`, `status`, `smoke` and `stop`.

| Machine | AMD Ryzen 9 7950X3D (16 cores, 32 threads, AVX2), 32 GiB RAM, NVIDIA RTX 4060 Ti 16 GB (GPU tables only), Linux x86_64 |
|---|---|
| llama.cpp | official release `b13520` (`llama-b13520-bin-ubuntu-x64.tar.gz`) |
| `./scripts/start` until ready | 1.0 s (model file already in the OS cache) |
| Peak memory, llama-server (`VmHWM`) | 1.7 GiB (without the vision projector) |
| Peak memory, velanovus (`VmHWM`) | 11 MiB |
| Reading the prompt | ≈ 149 tokens/s (a new question with experts, ≈ 500 tokens: 3.3 – 3.5 s) |
| Generation speed | ≈ 26 tokens/s |
| Disk | 1.1 GiB model + ~25 MiB llama.cpp + ~8 MiB velanovus |

This is a fast desktop CPU: expect several times slower generation on laptops and older
CPUs, and longer first starts when the model is read from disk. These are measurements
of one machine, not minimum requirements. To measure yours:

```bash
./scripts/start && ./scripts/smoke
grep VmHWM /proc/"$(pgrep -f -n llama-server)"/status
grep 'eval time' ~/.local/state/velanovus/llama-server.log | tail -n 2
```

On the GPU, with the official Vulkan build and all layers on the RTX 4060 Ti:

| Model | Reading | Writing |
|---|---:|---:|
| 4B | 4 680 tokens/s | 143 tokens/s |
| 27B | 845 tokens/s | 29 tokens/s |

## Changing the model

Stop Velanovus, download and verify the new GGUF (SHA-256 and license), then
`./scripts/setup --reconfigure --model /path/new.gguf` (and `--context N` if the model
supports more; `--mmproj` with its projector, or `--no-mmproj`). Larger models need more memory: about the file size plus context buffers.
Run `./scripts/doctor --configured && ./scripts/start && ./scripts/smoke` afterwards.

## Offline installation

Everything can be installed on a machine without network. On a connected machine collect:

| File | Check |
|---|---|
| `velanovus-<version>-linux-amd64.tar.gz` + `SHA256SUMS` | `sha256sum -c SHA256SUMS` |
| `llama-<build>-bin-ubuntu-vulkan-x64.tar.gz` | SHA-256 shown on the llama.cpp release page |
| your `.gguf` model | SHA-256 from the model page (above for the recipe) |

Copy them, verify the checksums **on the offline machine**, extract, and run
`./scripts/setup --binary ./bin/velanovus --model … --llama-server … --non-interactive`.
Building from source offline also works: Velanovus has no Go dependencies outside the
standard library, so `go build` needs only a Go toolchain (`GOTOOLCHAIN=local` prevents
toolchain downloads).
