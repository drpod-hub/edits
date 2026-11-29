#!/usr/bin/env python3
"""Generate the text cards used by roteiro_lpu.json into assets/fofoca/lpu/.

Usage:  python3 fofoca/make_cards_lpu.py
Also crops meme_mentalista.jpg -> meme_mentalista_crop.jpg if the meme is there.
"""
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "assets", "fofoca", "lpu")
F = os.path.join(ROOT, "fonts")
ORANGE, WHITE, GREY, RED = (255, 165, 0), (245, 245, 245), (170, 170, 170), (230, 60, 50)


def f(weight, size):
    return ImageFont.truetype(os.path.join(F, f"Poppins-{weight}.ttf"), size)


def wrap(d, text, fnt, maxw):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=fnt) > maxw and cur:
            out.append(cur)
            cur = w
        else:
            cur = t
    return out + [cur]


def card(name, lines, tag=None, bar=ORANGE, w=900):
    """lines: [(text, weight, size, colour)] -> dark headline card with a coloured top bar."""
    d = ImageDraw.Draw(Image.new("RGB", (w, 10)))
    rows = []
    for text, wt, sz, col in lines:
        fn = f(wt, sz)
        rows += [(ln, fn, col, int(sz * 1.25)) for ln in wrap(d, text, fn, w - 110)]
        rows.append((None, None, None, 18))
    h = 70 + sum(r[3] for r in rows) + (90 if tag else 30)
    img = Image.new("RGB", (w, h), (24, 24, 26))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 14], fill=bar)
    y = 60
    for ln, fn, col, lh in rows:
        if ln:
            d.text((55, y), ln, font=fn, fill=col)
        y += lh
    if tag:
        tf = f("Bold", 30)
        tw = d.textlength(tag, font=tf)
        d.rounded_rectangle([55, y + 5, 55 + tw + 40, y + 60], 10, outline=RED, width=4)
        d.text((75, y + 13), tag, font=tf, fill=RED)
    img.save(os.path.join(D, f"{name}.png"))


def main():
    os.makedirs(D, exist_ok=True)
    card("alegacao", [("O QUE O POST DIZIA", "Bold", 34, GREY),
                      ("Uma estudante teria sido vítima de violência sexual dentro do alojamento feminino",
                       "Bold", 50, WHITE)], tag="NÃO CONFIRMADO")
    card("acusacao", [("O QUE O POST DIZIA", "Bold", 34, GREY),
                      ("A universidade teria mandado a aluna embora sem investigar", "Bold", 50, WHITE)],
         tag="NÃO CONFIRMADO")
    card("nao_confirmado", [("STATUS DA DENÚNCIA", "Bold", 34, GREY), ("NADA CONFIRMADO", "ExtraBold", 84, RED)],
         bar=RED)
    card("protesto_datas", [("27 E 28 DE SETEMBRO", "ExtraBold", 66, ORANGE),
                            ("Alunos protestam no campus da LPU, em Phagwara (Punjab)", "SemiBold", 42, WHITE)])
    card("violencia", [("O PROTESTO SAIU DO CONTROLE", "Bold", 34, GREY),
                       ("Depredação", "ExtraBold", 70, WHITE), ("Incêndio", "ExtraBold", 70, ORANGE),
                       ("Confronto com a polícia", "ExtraBold", 60, WHITE)], bar=RED)
    card("presos", [("SEGUNDO A POLÍCIA", "Bold", 34, GREY), ("9 presos", "ExtraBold", 84, ORANGE),
                    ("7 deles estudantes", "SemiBold", 46, WHITE),
                    ("20 nomes no registro policial (FIR)", "SemiBold", 46, WHITE)])
    card("justica", [("O CASO FOI PARAR NA", "Bold", 34, GREY), ("JUSTIÇA", "ExtraBold", 100, ORANGE)])
    card("tribunal", [("TRIBUNAL SUPERIOR DE PUNJAB E HARYANA", "Bold", 34, GREY),
                      ("Pergunta à polícia: o crime aconteceu ou não?", "Bold", 54, WHITE)])
    card("interrogacao", [("?", "ExtraBold", 300, ORANGE)], w=520)
    card("vitima", [("ATÉ A ÚLTIMA ATUALIZAÇÃO", "Bold", 34, GREY),
                    ("Suposta vítima: não identificada", "Bold", 58, WHITE)])
    card("duas_coisas", [("EQUIPE ESPECIAL INVESTIGA", "Bold", 34, GREY),
                         ("1. A denúncia", "ExtraBold", 64, ORANGE), ("2. A origem do post", "ExtraBold", 64, ORANGE)])
    card("lado_a", [("SE FOR VERDADE", "ExtraBold", 72, ORANGE),
                    ("a denúncia merecia ser investigada desde o primeiro dia", "SemiBold", 46, WHITE)])
    card("lado_b", [("SE NÃO FOR", "ExtraBold", 72, RED),
                    ("um post anônimo terminou em incêndio e prisões", "SemiBold", 46, WHITE)], bar=RED)
    card("seguir", [("SEGUE PRA", "ExtraBold", 60, WHITE), ("PARTE 2", "ExtraBold", 110, ORANGE),
                    ("fontes na descrição", "SemiBold", 38, GREY)])
    m = os.path.join(D, "meme_mentalista.jpg")
    if os.path.exists(m):  # the meme is a phone screenshot: keep only the picture
        Image.open(m).crop((55, 340, 682, 966)).save(os.path.join(D, "meme_mentalista_crop.jpg"), quality=95)
    print("cards ->", D)


if __name__ == "__main__":
    main()
