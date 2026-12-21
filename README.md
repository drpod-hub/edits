# Popular vs Best — Part 5

Generator for a 1080×1920 "Popular vs Best Songs" edit in the OWNeast format (title block, covers down the left, each song popping in with its rating while its clip plays behind it).

Albums: Life After Death · All Eyez On Me · Donda · MBDTF · Utopia — 10 songs × 5.5 s = 55 s.

## Render

```bash
pip install pillow          # ffmpeg must be on PATH
python3 make_video.py       # -> output/popular_vs_best_part5.mp4
```

## Add your media

Drop files at the paths listed in `config.json` (or edit the paths):

| Folder | What | Notes |
|---|---|---|
| `assets/covers/` | album art (`life_after_death.jpg`, `all_eyez_on_me.jpg`, `donda.jpg`, `mbdtf.jpg`, `utopia.jpg`) | any size, centre-cropped to square |
| `assets/clips/` | music-video clip per song (`hypnotize.mp4`, …) | auto-cropped to 9:16; set `clip_start` (seconds) |
| `assets/audio/` | song audio per song (`hypnotize.mp3`, …) | set `audio_start` to the part you want (hook/drop) |

Anything missing falls back to a placeholder (generated cover card, blurred-cover background, silence). If a song has a clip but no audio file, the clip's own audio is used.

## Customize

In `config.json`: song picks, ratings, name colours, title lines, handle, `segment_seconds`, `fps` (reference is 60).

---

# Clash Royale TV Royale → YouTube Short

`clash_short/` turns the 16:9 TV Royale video into a ~32 s 1080×1920 Short: a hook on the Evo Electro Giant, then four numbered beats (Hero Electro Wizard, Season 3 C.H.A.O.S, Keep The Lights On, Evo Electro Giant), a comment CTA, and a loop back to the hook.

```bash
python3 clash_short/make_short.py --source path/to/tv_royale.mp4   # -> output/clash_royale_short.mp4
```

Edit `clash_short/edit.json` to change cuts (`src`, `dur`), framing (`mode` square/wide, `cx` crop centre, `zoom`), chapter headers and captions (`*word*` = yellow, `|` = line break).

## Find Gus (Brawl Stars animation) → YouTube Short

`gus_short/edit.json` cuts the 100 s "Help find Gus" animation into a ~39 s mystery-hook Short (opens on the empty cart, retells the ride, ends on the FIND GUS card and loops). Same generator:

```bash
python3 clash_short/make_short.py gus_short/edit.json --source path/to/find_gus.mp4   # -> output/find_gus_short.mp4
```

---

# Shorts automáticos (`auto_short.py`)

Transforma qualquer vídeo horizontal num Short vertical sem editar nada: detecta as cenas, escolhe os momentos com mais movimento e som, põe o melhor no começo como gancho, enquadra cada trecho onde está a ação e renderiza com legendas, zoom, flash, sons e barra de progresso.

**Instalar uma vez:** Python 3, `pip install -r requirements.txt` e o [ffmpeg](https://ffmpeg.org/download.html) no PATH.

**Usar:**
- Coloque os vídeos na pasta `entrada/` e dê dois cliques em `GERAR_SHORTS.bat` (ou rode `python auto_short.py`). Os Shorts saem em `prontos/`; vídeos já feitos são pulados.
- Ou arraste um vídeo em cima de `GERAR_SHORTS.bat`.

**Opções** (linha de comando):

```bash
python auto_short.py video.mp4 --titulo "O COELHO *SE VINGOU*" --gancho "ESPERA O *FINAL*..." \
    --legendas "OLHA ISSO|NINGUÉM ESPERAVA" --final "COMENTA *AQUI*" --musica minha_musica.mp3 --duracao 30
```

`*palavra*` fica amarela, `|` quebra a linha. Sem `--titulo`, o título vem do nome do arquivo. `--idioma en` troca as legendas padrão para inglês.

**Ajustar à mão:** cada Short gera `prontos/<nome>_edit.json`. Edite os trechos ou legendas e renderize de novo com `python clash_short/make_short.py prontos/<nome>_edit.json`.

## Guess-who quiz Short

`quiz_short/make_quiz.py` builds a "Guess the brawler" quiz: each brawler is cut out of its frame (difference against an empty background plate), shown full-screen and hidden behind a 3-2-1 countdown (silhouette, heavy pixels, blocky silhouette, a wandering spotlight, or an extreme zoom on a detail), then revealed with its name. The look is kept plain on purpose: the source's own blurred backdrop, the title and names in Lilita One, and a per-round comment (`say` in the JSON) in the native white-box caption style (TikTok Sans, `fonts/`, OFL) with inline Twemoji (`quiz_short/emoji/`, CC-BY 4.0). Reveal lengths vary slightly per round. Text uses Lilita One (`fonts/`, OFL), the face Brawl Stars uses. Rounds go in `quiz_short/quiz.json` (hard mode) or `quiz_short/quiz_impossible.json`. Sound effects are CC0 one-shots from freesound.org (`quiz_short/sfx/CREDITS.txt`); add a trending sound in the Shorts editor. `QUIZ_STILLS=0.5,4.6 QUIZ_STILLS_DIR=dir` writes PNG stills only, for quick checks. Needs `cairosvg` only to re-render the emoji PNGs.

```bash
python3 quiz_short/make_quiz.py quiz_short/quiz.json --source path/to/video.mp4   # -> output/guess_the_brawler_hard.mp4
```

### Guess-the-card (one answer, N hints)

`quiz_short/card_quiz.py` takes one frame of the answer, crops it to 9:16 around the troop and shows it heavily pixelated, a little sharper with every hint, then the clean frame and the name. Hints are our own text in the same caption style. Example: `python3 quiz_short/card_quiz.py quiz_short/card_pekka.json --source path/to/video.mp4`.
