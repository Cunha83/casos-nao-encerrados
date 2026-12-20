# Casos Não Encerrados — Documentary Motion Pipeline

Pipeline de documentário policial em motion design em Português (PT-BR), estilizado em **Editorial Archival CRT** com paleta escura de arquivo (**preto, sépia e amarelo**), ilustrações editoriais (sem fotos reais de vítimas ou documentos reais reproduzidos), narração grave neural (`pt-BR-AntonioNeural`), trilha original contínua de tensão em Ré menor, foley de arquivo e legendas embutidas de uma linha.

## Estrutura do Projeto

- `scripts/` — Pipeline Python completo:
  - `build_audio.py`: síntese vocal com `WordBoundary`, legendas `.ass`, foley e mixagem master com ducking (`sidechaincompress`)
  - `gen_music.py`: síntese original de trilha discreta de tensão (pad sombrio, felt piano, pulso grave e ambiência)
  - `gen_crt_overlay.py`: geração de scanlines CRT e vinheta quente de arquivo
  - `render_common.py`: biblioteca visual compartilhada (paleta, selos `FATO`/`HIPÓTESE`/`RELATO`/`LENDA`, bilhete, laudo, mapa RJ, carimbos)
  - `render_long.py`: renderização do documentário longo `1920×1080`
  - `render_shorts.py`: renderização dos Shorts verticais `1080×1920`
  - `build_thumbnail.py`: geração da thumbnail `1280×720`
  - `verify_deliverables.py`: auditoria técnica e geração da folha de contato QA
- `assets/` — Overlays CRT e ilustrações editoriais (`assets/illustrations/`)
- `audio/` — Faixas master (`.m4a`), legendas sincronizadas (`.ass`) e `timeline_ep01.json`
- `audit/` — Folha de contato visual (`qa_contact_sheet.png`)

## Episódio 01 — Caso das Máscaras de Chumbo

Arquivos finais (vídeos `.mp4` rastreados via Git LFS):

- `ep01-mascaras-de-chumbo-longo.mp4` (`1920×1080`, `30 fps`, `556.00s` / `9.27 min`)
- `ep01-thumbnail.png` (`1280×720`)
- `ep01-short1-aguardar-sinal.mp4` (`1080×1920`, `30 fps`, `32.10s`)
- `ep01-short2-exame.mp4` (`1080×1920`, `30 fps`, `43.20s`)
