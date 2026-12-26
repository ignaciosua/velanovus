# Third-party notices

Files under `server/` that come from other projects. The ones marked with * are not in the repository: `scripts/assets` downloads them from their official npm package (pinned by SHA-256) before building, and the published binary includes them.

- **Mermaid 11.4.1** (MIT)*: `ui/mermaid.js`
- **Chart.js 4.4.6** (MIT)*: `ui/chart.js`
- **AntV Infographic 0.2.20** (MIT)*: `ui/infografia.js`
- **Basecoat 1.3.0** (MIT)*: `ui/basecoat.js, ui/basecoat.css`
- **Tailwind CSS browser 4.3.5** (MIT)*: `ui/tailwind.js`
- **KaTeX 0.16.22** (MIT)*: `ui/katex/`
- **Lucide 1.83.0** (ISC): `ui/iconos.json`
- **Nunito (Fontsource 5.3.0)** (OFL-1.1): `ui/nunito.css`
- **three.js r181** with GLTFLoader, SkeletonUtils and OrbitControls (MIT): `ui/three3d.js`
- **Playfair Display, Montserrat, Lora, Poppins, Space Grotesk, DM Serif Display, Inter, Merriweather** (Fontsource 5.3.0, OFL-1.1): `ui/fuentes.json`
- Built-in skills in `habilidades/`, shortened and rewritten in Spanish (each file names its source and version), from **mattpocock/skills**, **obra/superpowers**, **addyosmani/agent-skills**, **backnotprop/pstack** and **DietrichGebert/ponytail** (all MIT)
- Built-in skills `excel`, `word` and `presentacion` in `habilidades/`, shortened and rewritten in Spanish from the `xlsx`, `docx` and `pptx` skills of **anthropics/skills** (Apache-2.0): https://github.com/anthropics/skills
- Built-in skills `acta` and `pdf` in `habilidades/`, shortened and rewritten in Spanish from `meeting-action-items` and `pdf` of **NousResearch/hermes-agent** (MIT, Copyright (c) 2025 Nous Research): https://github.com/NousResearch/hermes-agent
- **goldmark 1.8.7** (MIT): Go module
- Ground photos in `ui/suelos/`: CC0 scans
- Sky photos in `ui/cielos/` and the pictures in `ui/portada/` and `ejemplos/`: generated with Velanovus

## Optional downloads

Not part of Velanovus and never redistributed here. `scripts/models get NAME` downloads them from their authors (pinned, see `expertos/modelos.json`):

- **Opus-MT** es-en and en-es by Helsinki-NLP (Apache-2.0), ONNX conversions by Xenova: https://huggingface.co/Helsinki-NLP/opus-mt-es-en, https://huggingface.co/Helsinki-NLP/opus-mt-en-es, https://huggingface.co/Xenova/opus-mt-es-en and https://huggingface.co/Xenova/opus-mt-en-es
- **GeoNames** gazetteer and postal codes (CC BY 4.0): https://www.geonames.org/
- **Unicode CLDR** country names in Spanish (Unicode-3.0): https://github.com/unicode-org/cldr-json
- **Wikipedia** introductions (CC BY-SA 4.0), ZIM edition by Kiwix: https://download.kiwix.org/zim/wikipedia/
- **GLiNER-X small** by Knowledgator (Apache-2.0): https://huggingface.co/knowledgator/gliner-x-small
- **mmarco-mMiniLMv2-L12-H384-v1** by Sentence Transformers (Apache-2.0): https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1
- **Qwen3-Embedding-0.6B** by the Qwen team (Apache-2.0), ONNX conversion by onnx-community: https://huggingface.co/onnx-community/Qwen3-Embedding-0.6B-ONNX
- **multilingual-e5-small** (MIT): https://huggingface.co/intfloat/multilingual-e5-small
- **Pixel Art Atlas 1.4M** (CC0-1.0): https://huggingface.co/datasets/Angais/pixel-art-atlas-1.4m
- **Lumina SFX** (MIT code; Lumina Open Game Audio License 1.0 for the sounds: free in games, apps and videos, but not as a sound pack or training data): https://github.com/LuminaBench/lumina-sfx
- **Polyfork** models (CC-BY-4.0, credited in each scene): https://polyfork.dev
- **Asr4All** speech to text by FUTO (FUTO Model Weights License 1.0; commercial use allowed, but not bulk surveillance, profiling, intelligence gathering, monitoring people in custody or targeting protected activity; if you offer it to others as a service, your terms must pass these limits on): https://huggingface.co/futo-org/asr4all-m-es and https://huggingface.co/futo-org/asr4all-m
- **Kokoro-82M** voices (Apache-2.0): https://huggingface.co/ggml-org/Kokoro-82M-GGUF
- **Silero VAD** (MIT): https://github.com/snakers4/silero-vad
- **AST AudioSet** (BSD-3-Clause): https://huggingface.co/onnx-community/ast-finetuned-audioset-10-10-0.4593-ONNX
- **ECAPA-TDNN** by SpeechBrain (Apache-2.0): https://huggingface.co/speechbrain/lang-id-voxlingua107-ecapa and https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb
- **DeepFilterNet3** (MIT or Apache-2.0): https://github.com/Rikorose/DeepFilterNet
- **HTDemucs** by Meta (MIT), ONNX conversion by StemSplit: https://huggingface.co/StemSplitio/htdemucs-onnx
- **Bonsai 2.5 27B** by PrismML (Apache-2.0): https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF
- **PP-OCRv6** by PaddleOCR, packaged by RapidOCR (Apache-2.0): https://github.com/RapidAI/RapidOCR
- **Florence-2 base** by Microsoft (MIT): https://huggingface.co/onnx-community/Florence-2-base
- **D-FINE small** (Apache-2.0): https://huggingface.co/onnx-community/dfine_s_coco-ONNX
- **SAM 2.1 tiny** by Meta (Apache-2.0): https://huggingface.co/onnx-community/sam2.1-hiera-tiny-ONNX
- **BiRefNet lite** (MIT): https://huggingface.co/onnx-community/BiRefNet_lite-ONNX
- **Real-ESRGAN x4plus** (BSD-3-Clause, Copyright (c) 2021 Xintao Wang): https://github.com/xinntao/Real-ESRGAN
- **Depth Anything V2 small** (Apache-2.0): https://huggingface.co/onnx-community/depth-anything-v2-small
- **YuNet** by OpenCV Zoo (MIT): https://huggingface.co/opencv/face_detection_yunet
- **SigLIP 2 base** by Google (Apache-2.0): https://huggingface.co/onnx-community/siglip2-base-patch16-224-ONNX
- **ACE Music V1 Flash** by [ACE Music](https://acemusic.ai) (ACE Music v1 Flash Community License Agreement, Copyright © 2026 TimeDomain, Inc.; not open source), converted by audio.cpp: https://huggingface.co/audio-cpp/ACE-Music-V1-Flash-GGUF
- **Idol** by Sperid Labs, model and code (Apache-2.0): https://huggingface.co/speridlabs/idol and https://github.com/speridlabs/idol-sdk
- **FLUX.2 klein 4B color encoder** by Black Forest Labs (Apache-2.0): https://huggingface.co/black-forest-labs/FLUX.2-klein-4B
- **DINOv3 ViT-H+** by Meta (DINOv3 License; not open source), as published by timm: https://huggingface.co/timm/vit_huge_plus_patch16_dinov3.lvd1689m
- **NSFW image detection** by Falconsai (Apache-2.0): https://huggingface.co/onnx-community/nsfw_image_detection-ONNX
- **Stick figure video sounds and font**, from https://github.com/kaomei/stickman-video-director: music by Kevin MacLeod (incompetech.com) and *Nature Sounds Pack* by Antoine Goumain (https://opengameart.org/content/nature-sounds-pack), both CC BY 4.0 and credited in each video that uses them, Poppins (OFL-1.1); the other sounds are CC0-1.0. The author of every sound is in the `CREDITS.md` that comes with the download

## Optional tools downloaded by scripts

Not part of Velanovus, never redistributed here, and installed only when you run these commands:

- **OBLITERATUS** (GNU AGPL-3.0-or-later), abliteration toolkit: https://github.com/elder-plinius/OBLITERATUS (`scripts/setup-ablitera` fetches commit `468782acea1022e21c3fa1a341b80ef014e618fc`)
- **Heretic / heretic-llm 2.1.0** (GNU AGPL-3.0-or-later): https://github.com/p-e-w/heretic (`scripts/setup-ablitera`)
- **llama.cpp `b13520`** conversion script and `llama-quantize` (MIT): https://github.com/ggml-org/llama.cpp (`scripts/setup-ablitera`)
- **flash-linear-attention 0.5.2** (MIT) and **causal-conv1d 1.7.0** (BSD-3-Clause), prebuilt CUDA wheel from https://github.com/Dao-AILab/causal-conv1d (`scripts/setup-ablitera`, for OBLITERATUS on Qwen3.5)
- **python-build-standalone `20261215`, CPython 3.13.18** (packaging MPL-2.0; Python under the PSF License; pinned by SHA-256): https://github.com/astral-sh/python-build-standalone. Downloaded by `scripts/get.sh` only when the computer has no Python 3.12–3.14 with `venv`; kept in `~/.local/share/velanovus/python` for Velanovus alone.
- **Electron `v45.8.2`** (MIT; includes Chromium under BSD-3-Clause and the licenses listed in its `LICENSES.chromium.html`; pinned by SHA-256): https://github.com/electron/electron. Downloaded by `scripts/app` the first time the desktop app is opened; kept in `~/.local/share/velanovus/escritorio`.
- **Docker Engine `29.10.2`** static binaries and rootless extras (Apache-2.0; includes containerd, runc and RootlessKit under Apache-2.0) from https://download.docker.com/linux/static/stable/x86_64/, and **Docker Compose `v5.8.1`** (Apache-2.0) from https://github.com/docker/compose, pinned by SHA-256. Downloaded by `scripts/setup-docker` only when PentAGI is chosen; kept in `~/.local/share/velanovus/docker`.
- **PentAGI `v2.3.0`** (source MIT, Copyright (c) 2025 PentAGI Development Team; Docker images under the VXControl EULA, https://github.com/vxcontrol/pentagi/blob/bfe9bf15a5748c71d265cad6c1ef8eab293ce98b/EULA.md; includes the VXControl Cloud SDK, AGPL-3.0 with an exception for PentAGI): https://github.com/vxcontrol/pentagi (`scripts/setup-pentagi`)

These tools are governed by their own licenses. The abliterated models you create are governed
by the license of the model you started from (for example Apache-2.0 for Qwen3.5-4B).

## Logic adapted from other projects

Rewritten in Python with NumPy so these models run without PyTorch:

- Speech segments in `expertos/externos/vad.py`: Silero VAD (MIT, Copyright (c) 2020-present Silero Team).
- Spectrum, features and filtering in `expertos/externos/limpia_voz.py`: DeepFilterNet / libDF (MIT or Apache-2.0, Copyright (c) 2021 Hendrik Schröter).
- The ECAPA-TDNN network in `expertos/ecapa.py`: SpeechBrain (Apache-2.0).
- Picture preparation and text boxes in `expertos/externos/ocr.py`: RapidOCR and PaddleOCR (Apache-2.0).
- The upscaling network in `expertos/catalogos/escala.py`: the RRDBNet architecture of BasicSR / Real-ESRGAN (Apache-2.0 and BSD-3-Clause, Copyright (c) 2021 Xintao Wang).

- The skeleton of the stick figure videos: `expertos/monitos/{actor,drawing,performance,poses}.py` are unmodified files of stickman-video-director (MIT, Copyright (c) 2026 Stickman Video Director contributors; full text in `expertos/monitos/LICENSE-stickman-video-director`).

The MIT terms are the same as in the texts below.

## License texts

### Mermaid 11.4.1

```text
The MIT License (MIT)

Copyright (c) 2014 - 2022 Knut Sveidqvist

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Chart.js 4.4.6

```text
The MIT License (MIT)

Copyright (c) 2014-2024 Chart.js Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

### AntV Infographic 0.2.20

```text
MIT License

Copyright (c) 2025 AntV

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Basecoat 1.3.0

```text
MIT License

Copyright (c) 2025 Ronan Berder

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Tailwind CSS browser 4.3.5

```text
MIT License

Copyright (c) Tailwind Labs, Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### KaTeX 0.16.22

```text
The MIT License (MIT)

Copyright (c) 2013-2020 Khan Academy and other contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Lucide 1.83.0

```text
ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

The following Lucide icons are derived from the Feather project:

airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out

The MIT License (MIT) (for the icons listed above)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Nunito (Fontsource 5.3.0)

```text
Copyright 2014 The Nunito Project Authors (https://github.com/googlefonts/nunito) Nunito-Italic[wght].ttf: Copyright 2014 The Nunito Project Authors (https://github.com/googlefonts/nunito)

This Font Software is licensed under the SIL Open Font License, Version 1.1.
This license is copied below, and is also available with a FAQ at:
http://scripts.sil.org/OFL


-----------------------------------------------------------
SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
-----------------------------------------------------------

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide
development of collaborative font projects, to support the font creation
efforts of academic and linguistic communities, and to provide a free and
open framework in which fonts may be shared and improved in partnership
with others.

The OFL allows the licensed fonts to be used, studied, modified and
redistributed freely as long as they are not sold by themselves. The
fonts, including any derivative works, can be bundled, embedded,
redistributed and/or sold with any software provided that any reserved
names are not used by derivative works. The fonts and derivatives,
however, cannot be released under any other type of license. The
requirement for fonts to remain under this license does not apply
to any document created using the fonts or their derivatives.

DEFINITIONS
"Font Software" refers to the set of files released by the Copyright
Holder(s) under this license and clearly marked as such. This may
include source files, build scripts and documentation.

"Reserved Font Name" refers to any names specified as such after the
copyright statement(s).

"Original Version" refers to the collection of Font Software components as
distributed by the Copyright Holder(s).

"Modified Version" refers to any derivative made by adding to, deleting,
or substituting -- in part or in whole -- any of the components of the
Original Version, by changing formats or by porting the Font Software to a
new environment.

"Author" refers to any designer, engineer, programmer, technical
writer or other person who contributed to the Font Software.

PERMISSION & CONDITIONS
Permission is hereby granted, free of charge, to any person obtaining
a copy of the Font Software, to use, study, copy, merge, embed, modify,
redistribute, and sell modified and unmodified copies of the Font
Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components,
in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled,
redistributed and/or sold with any software, provided that each copy
contains the above copyright notice and this license. These can be
included either as stand-alone text files, human-readable headers or
in the appropriate machine-readable metadata fields within text or
binary files as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font
Name(s) unless explicit written permission is granted by the corresponding
Copyright Holder. This restriction only applies to the primary font name as
presented to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font
Software shall not be used to promote, endorse or advertise any
Modified Version, except to acknowledge the contribution(s) of the
Copyright Holder(s) and the Author(s) or with their explicit written
permission.

5) The Font Software, modified or unmodified, in part or in whole,
must be distributed entirely under this license, and must not be
distributed under any other license. The requirement for fonts to
remain under this license does not apply to any document created
using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions are
not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL THE
COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL
DAMAGES, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM
OTHER DEALINGS IN THE FONT SOFTWARE.
```

### goldmark 1.8.7

```text
MIT License

Copyright (c) 2019 Yusuke Inuzuka

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### Built-in skills (`server/habilidades/`)

```text
MIT License

Copyright (c) 2026 Matt Pocock
Copyright (c) 2025 Jesse Vincent
Copyright (c) 2025 Addy Osmani
Copyright (c) 2026 Lauren Tan
Copyright (c) 2026 DietrichGebert

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
