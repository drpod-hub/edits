#!/bin/bash
# Baixa os videos da historinha do Soulja Boy para a pasta "soulja_videos" na Mesa.
# Nao instala nada: as ferramentas ficam numa pasta temporaria, apagada no final.

DEST="$HOME/Desktop/soulja_videos"
TMP="$(mktemp -d)" || exit 1
trap 'rm -rf "$TMP"' EXIT

# id do YouTube | nome do arquivo
VIDEOS="
8UFIYGkROII|01_clipe_crank_that
OHggiIOQJcY|02_entrevista_breakfast_club
EKT8pxUy9mY|03_ao_vivo_vma_2007
f1rjhVe59ek|04_mostrando_fl_studio
akMb9rtZTsg|05_fala_da_versao_demo
yMHygHL-obQ|06_danca
mKhNmoTrzDI|07_bastidores
"

falhou() {
  echo
  echo "ERRO: $1"
  echo "Tire um print desta janela e me mande."
  exit 1
}

mkdir -p "$DEST" || falhou "nao consegui criar a pasta na Mesa."
echo "Preparando (uns 80 MB, so desta vez)..."

YT="https://github.com/yt-dlp/yt-dlp/releases/latest/download"
curl -fL --retry 3 -# -o "$TMP/yt-dlp_macos" "$YT/yt-dlp_macos" || falhou "nao baixei o yt-dlp. Confira a internet."
curl -fsSL --retry 3 -o "$TMP/sums" "$YT/SHA2-256SUMS" || falhou "nao baixei a verificacao do yt-dlp."
(cd "$TMP" && grep ' yt-dlp_macos$' sums | shasum -a 256 -c - >/dev/null) || falhou "o yt-dlp veio corrompido. Rode de novo."
chmod +x "$TMP/yt-dlp_macos"

# O YouTube exige um interpretador de JavaScript; o Deno e um arquivo so.
case "$(uname -m)" in
  arm64) ARCH=aarch64 ;;
  *)     ARCH=x86_64 ;;
esac
curl -fL --retry 3 -# -o "$TMP/deno.zip" \
  "https://github.com/denoland/deno/releases/latest/download/deno-$ARCH-apple-darwin.zip" || falhou "nao baixei o Deno."
unzip -q "$TMP/deno.zip" -d "$TMP" || falhou "nao abri o Deno."

OK=0
RUINS=""
for LINHA in $VIDEOS; do
  ID="${LINHA%%|*}"
  NOME="${LINHA#*|}"
  echo
  echo "== $NOME"
  # Imagem e som em arquivos separados: assim nao precisa de ffmpeg.
  "$TMP/yt-dlp_macos" --ignore-config --no-playlist --no-mtime --retries 5 \
    --js-runtimes "deno:$TMP/deno" --fixup never \
    -f "bv[vcodec^=avc1][height<=1080]/b[ext=mp4]/b,ba[ext=m4a]/ba" \
    -o "$DEST/$NOME.%(ext)s" "https://www.youtube.com/watch?v=$ID" </dev/null
  if [ -s "$DEST/$NOME.mp4" ]; then OK=$((OK + 1)); else RUINS="$RUINS $NOME"; fi
done

echo
echo "------------------------------------------"
echo "Pronto: $OK de 7 videos em Mesa > soulja_videos"
[ -n "$RUINS" ] && echo "Nao baixaram:$RUINS"
echo "Agora arraste os arquivos dessa pasta para a conversa."
[ "$OK" -gt 0 ] && open "$DEST"
exit 0
