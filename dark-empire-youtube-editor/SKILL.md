---
name: dark-empire-youtube-editor
description: >-
  Edita e renderiza documentários faceless 16:9 Full HD (1920x1080, 30 fps) para o YouTube
  no estilo Dark Empire (Arquivo Dossiê Técnico) a partir de uma pasta contendo um áudio de
  narração (.mp3/.wav) e um arquivo de título + roteiro (.txt). Usa EXCLUSIVAMENTE vídeos
  reais do YouTube e fotografias reais do Wikimedia Commons (PROIBIDO usar Pexels ou Pixabay),
  aplica a Regra dos 4 Segundos (cortes <= 4,0s com zoom/pan cúbico 1.04->1.14), gera cartões
  em papel e animações de dados/mapas 1080p30 sincronizados com números falados, normaliza o
  áudio a -14,0 LUFS, exporta legendas .srt, 5 miniaturas (Anton dourado + branco) e pacote
  de publicação com capítulos. Use sempre que o usuário pedir para editar um vídeo 16:9 para
  o YouTube estilo Dark Empire com vídeos e fotos reais.
---

# Dark Empire YouTube 16:9 Documentary Editor (100% Portátil)

Esta skill executa o pipeline completo de edição e renderização de documentários **16:9 Full HD (`1920x1080`, `30 fps`)** no estilo **Dark Empire (Arquivo Dossiê Técnico)** em qualquer computador, sem depender da instalação do painel antigo.

---

## Regras Inegociáveis do Estilo

1. **PROIBIDO Pexels e Pixabay (Zero Banco Genérico):**
   - **Fotografias (`~75–80%` dos cortes):** **100% Wikimedia Commons** (`filetype:bitmap` e `Category:...`, licenças livres `PD`, `CC0`, `CC-BY`, `CC-BY-SA`, resolução `>= 1200 px`), buscando sempre as marcas, modelos, fábricas, cidades, peças mecânicas e personagens reais citados no roteiro.
   - **Vídeos (`~20–25%` dos cortes):** **100% YouTube** (janelas reais de `4,2 s` extraídas com `yt-dlp --download-sections` e leve crop de `8%` nas bordas para eliminar marcas d'água de canto) + vídeos enciclopédicos do Wikimedia Commons (`filetype:video`).
   - **Proibido apresentador/podcast e legenda queimada:** Na auditoria da folha de contato (`qa_folha_final.jpg`), qualquer corte de vídeo que mostre apresentador com microfone ou legenda queimada na tela deve ser descartado e substituído antes da entrega.
2. **Regra dos 4 Segundos (`corte_max_s <= 4,0 s`):**
   - Nenhum corte de foto ou vídeo de fundo pode ultrapassar `4,00 s` (alvo ideal: `3,2 s` a `3,8 s`).
   - Toda foto recebe movimento contínuo e suave (`perspective` cúbico no FFmpeg: zoom `1.04 -> 1.14` alternando `"in"`, `"out"`, `"left"`, `"right"` com `drift = 0.03`).
3. **Cartões em Papel, Animações de Dados e Capítulos (`1080p30`):**
   - Criar **1 peça visual animada a cada ~50–60 s** de vídeo (ex.: para 10 min de áudio, 10 a 12 peças animadas de `5,0 s` a `6,0 s` renderizadas via Pillow -> FFmpeg rawvideo `1080p30`), variando entre:
     - *Cartão Dossiê Polaroid em Papel Creme (`#EFE7D6`)*
     - *Laudo / Ficha Técnica de Bancada*
     - *Painel de Dados / Odômetro (`#0F1622` + `#F4B63F` âmbar + `#4FC3D9` ciano)*
     - *Mapa de Rota Animado (`MapaRota` com pinos e linha progressiva)*
     - *Barras Comparativas Animadas*
     - *Planta Técnica / Raio-X (fundo blueprint ciano com chamadas numeradas)*
     - *Comparação Lado a Lado em Papel (Antes vs. Depois / Escola Antiga vs. Hoje)*
     - *Checklist de Arquivo (`[✓]`)*
     - *Linha do Tempo Histórica Horizontal*
     - *Quadro de Veredito em 2 Colunas*
   - **Regra dos Números:** Todo número exibido em um cartão, animação ou miniatura **deve ser dito na narração** naquele exato parágrafo.
   - **Cartelas de Capítulo:** 8 a 12 cartelas *lower-third* (`CAPÍTULO 01 // LUGAR · DATA`) com fade-in/out sobre o primeiro corte do capítulo.
4. **Áudio Normalizado a `-14,0 LUFS`:**
   - Medir com `ebur128=peak=true` e aplicar ganho + limitador de transiente até atingir **`-14,0 LUFS` (± 0,3)** com pico verdadeiro **`<= -1,1 dBTP`** (`AAC 320 kbps, 48 kHz`).

---

## Estrutura de Recursos da Skill

Todos os scripts e fontes necessários já estão embutidos nesta skill (caminhos relativos à pasta desta skill):
- **Fontes oficiais Dark Empire:**
  - [Anton.ttf](./resources/fonts/Anton.ttf) (Display condensada para títulos, números grandes e miniaturas)
  - [ShareTechMono-Regular.ttf](./resources/fonts/ShareTechMono-Regular.ttf) (Tipografia técnica / máquina de escrever para kickers, rótulos e carimbos)
  - [BebasNeue.ttf](./resources/fonts/BebasNeue.ttf) e [ArchivoBlack.ttf](./resources/fonts/ArchivoBlack.ttf)
- **Scripts executáveis prontos:**
  - [passo1_transcrever_alinhar.py](./scripts/passo1_transcrever_alinhar.py) — Converte o áudio para `16 kHz WAV`, transcreve palavra por palavra com `faster-whisper` (GPU CUDA ou CPU int8), expande números por extenso em português e alinha com os parágrafos do roteiro (`master_transcript.json`).
  - [analisar_roteiro_e_video.py](./scripts/analisar_roteiro_e_video.py) — **Motor Anti-Repetição:** analisa a duração do vídeo, o ritmo por parágrafo, números, comparações, locais e CTAs do roteiro e consulta `~/.dark_empire_historico.json` para gerar um perfil visual único (`perfil_dinamico.json`) — evitando que o YouTube marque o canal como conteúdo genérico/repetitivo.
  - [passo2_baixar_midia_real.py](./scripts/passo2_baixar_midia_real.py) — Recebe um JSON de plano de buscas (`plano_buscas.json`) e baixa em paralelo as fotografias reais do **Wikimedia Commons** (recortadas em `1920x1080`) e as janelas de vídeo reais do **YouTube** (`1920x1080@30fps`).
  - [passo3_renderizar_filme.py](./scripts/passo3_renderizar_filme.py) — Monta a timeline (`<= 4,0 s` por corte), renderiza os lotes em paralelo com FFmpeg + zoom cúbico, normaliza o áudio a `-14,0 LUFS`, gera `legendas-youtube.srt`, `MINIATURAS/thumb_01..05.jpg` (com variação automática de layout), `PUBLICACAO_YOUTUBE.md`, `ATRIBUICAO_FONTES.md`, `LEIA-ME.md` e as folhas de auditoria `qa_folha_final.jpg` e `qa_miniaturas.jpg`.
  - [exemplo_tema_byd.py](./scripts/exemplo_tema_byd.py) — Implementação de referência de animações/cartões (apenas exemplo estrutural; **NUNCA** copiar as mesmas chamadas, cores ou textos para outros vídeos).

---

## Fluxo Passo a Passo Obrigatório

### Passo 1: Transcrição e Alinhamento com o Roteiro
1. Identifique na pasta do usuário o arquivo de áudio (`.mp3` / `.wav`) e o arquivo de texto com título + roteiro (`.txt`, onde a 1ª linha é o título e as demais são os parágrafos narrados).
2. Execute o script de transcrição e alinhamento:
   ```powershell
   python "<PASTA_DA_SKILL>/scripts/passo1_transcrever_alinhar.py" --pasta "<PASTA_DO_VIDEO>" --idioma pt
   ```
3. Confira no terminal se o casamento de palavras ficou `>= 90%` e se todos os parágrafos (`p00..pNN`) receberam timestamps contíguos em `trabalho/data/master_transcript.json`.

### Passo 2: Análise Dinâmica Anti-Repetição + Coleta 100% Commons + YouTube
1. Execute o analisador de roteiro e vídeo para gerar `trabalho/data/perfil_dinamico.json`:
   ```powershell
   python "<PASTA_DA_SKILL>/scripts/analisar_roteiro_e_video.py" --pasta "<PASTA_DO_VIDEO>"
   ```
2. **Regra Anti-Conteúdo-Genérico (Obrigatória):**
   - Leia `trabalho/data/master_transcript.json` e `trabalho/data/perfil_dinamico.json`.
   - **Nunca** repita as mesmas chamadas, mesmos títulos de capítulo, mesma sequência de cartões, mesma paleta de cores ou mesmo modelo de miniatura de vídeos anteriores.
   - Use **exatamente** a paleta (`tema_visual`), o estilo de capítulo (`estilo_capitulo`), o ritmo variável por fase (`gancho`, `exposicao`, `climax`, `fecho` — sempre `<= 4,0 s`), as chamadas selecionadas pelo conteúdo real (`chamadas_selecionadas`) e o estilo de miniatura indicados em `perfil_dinamico.json`.
   - Se `roteiro_ja_tem_cta` for `false` e o vídeo comportar, crie uma chamada contextual única ligada ao tema do vídeo (nunca uma frase genérica igual em todos os vídeos).
3. Crie na pasta `trabalho/` o script do tema específico deste vídeo contendo:
   - `COMMONS_PHOTO_QUERIES`: tags visuais concretas exclusivas deste roteiro no Wikimedia Commons.
   - `YOUTUBE_QUERIES`: 10 a 12 buscas específicas no YouTube para os vídeos reais deste assunto.
   - `PARA_TAGS`: tupla `(tag_principal, tag_secundaria)` para cada parágrafo `p00..pNN`.
   - `CHAPTERS`: capítulos dinâmicos conforme `meta_capitulos` e o estilo visual de `perfil_dinamico.json`.
   - `render_cards(...)` e `THUMB_SPECS`: apenas as chamadas necessárias conforme `chamadas_selecionadas` onde **todo número exibido é falado na narração**.
4. Execute o coletor de mídia real:
   ```powershell
   python "<PASTA_DA_SKILL>/scripts/passo2_baixar_midia_real.py" --pasta "<PASTA_DO_VIDEO>" --plano "<PASTA_DO_VIDEO>/trabalho/plano_buscas.json"
   ```

### Passo 3: Renderização dos Cartões, Timeline e Filme 16:9 Full HD
1. Gere os cartões animados (`trabalho/assets/cards_mp4/*.mp4`), as cartelas de capítulo (`trabalho/assets/chapters_png/*.png`) e o arquivo `trabalho/data/timeline.json`.
2. Execute a renderização final e geração de entregáveis:
   ```powershell
   python "<PASTA_DA_SKILL>/scripts/passo3_renderizar_filme.py" --pasta "<PASTA_DO_VIDEO>"
   ```

### Passo 4: Auditoria Visual Obrigatória (`read_file`)
1. Antes de entregar ao usuário, chame **`read_file`** nas duas folhas de auditoria geradas pelo Passo 3:
   - `<PASTA_DO_VIDEO>/trabalho/qa_folha_final.jpg` (grade 4×6 com 24 quadros do `.mp4` final)
   - `<PASTA_DO_VIDEO>/trabalho/qa_miniaturas.jpg` (as 5 miniaturas `1920x1080`)
2. Verifique:
   - Se algum vídeo do YouTube exibiu apresentador com microfone, rosto falando para a câmera ou legenda queimada. Se houver, remova o clipe de `timeline.json` e re-renderize **apenas os lotes (`seg_NNN_*.mp4`) afetados** (re-render incremental em ~30 s).
   - Se nas 5 miniaturas o texto dourado/branco não cobre o rosto de nenhuma pessoa e se a foto de fundo é nítida, colorida e 100% condizente com o tema.
