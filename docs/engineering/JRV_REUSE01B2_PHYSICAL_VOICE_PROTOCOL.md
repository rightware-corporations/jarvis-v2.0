# JRV-REUSE01-B2 — Protocolo de validação da voz física (preparação; NÃO executado)

Data: 03/12/2026. Âmbito: UC-029 (interacção por voz), JRV-01.02/01.04. Estado: **preparado, não executado**.
Para executar é preciso uma janela privada nova, autorizada explicitamente pelo operador (ABRIR_TUNEL), com o microfone
real do operador.

## Classificação obrigatória da evidência
| Classe | O que prova | O que NÃO prova |
|---|---|---|
| UNIT/FAKE (Vitest, unittest) | Lógica do VAD, da rejeição de pontuação e das rotas | Captura real, ruído, latência |
| SINTÉTICA (INT01 E2E: Chromium com `--use-file-for-fake-audio-capture`, fala sintética) | O caminho completo browser → STT → chat → TTS no mesmo build | Microfone, AGC/supressão de ruído reais, acústica |
| FÍSICA (operador, microfone real, browser real, túnel autorizado) | A aceitação da voz | Outros dispositivos ou ambientes |

Uma execução sintética nunca é descrita como física. O resultado físico mais recente é o do LIVE03: **FAIL**
(3 pedidos com 1 476–2 120 bytes, cerca de 1 s e `text_chars` 3).

## Diagnóstico disponível sem guardar áudio nem texto
`rightware/gui/policy.py::_observed` regista, por pedido `/v1/speech/*`: estado HTTP, segundos, `bytes_in`,
`ctype` e, na transcrição, `text_chars` (o comprimento, nunca o texto). Nada mais é registado. Áudio e
transcrições não são guardados.

## Pré-condições (a verificar antes de abrir a janela)
1. Build no HEAD da branch de integração: `python -m rightware.gui frontend-build`. Em `/v1/rightware/state`,
   `build.match` tem de ser `true`.
2. Ollama local com `qwen3.5:2b` já carregado (aquecido), para não confundir a latência do primeiro carregamento com
   a da voz.
3. `num_ctx` partilhado (REUSE01-B, `f3dea98`). Pré-encaminhamento aritmético e recibos activos (REUSE01-B2).
4. INT01 sintético verde no mesmo commit (sem isso, a sessão física não começa).

## Sequência física (ordem fixa; cada passo é PASS/FAIL com os números do `_observed`)
1. **Manual primeiro (caminho upstream):** "Gravar manualmente" → dizer «Quanto é doze vezes sete?» → "Terminar
   gravação". Critérios: `bytes_in` > 8 000; `text_chars` ≥ 10; o texto aparece no campo; resposta com recibo
   `✓ Recibo do anfitrião: calculadora … executada`.
2. **Manual, frase longa** (cerca de 8 s): `text_chars` ≥ 40; tempo de transcrição registado.
3. **Contínuo (VAD, 1 500 ms de silêncio, mínimo de 1 500 ms):** a mesma frase; depois uma pausa de cerca de 1 s
   a meio da frase. Critérios: a gravação não pára a meio; transcrições só de pontuação são recusadas e a escuta é
   retomada.
4. **Silêncio de 10 s em modo contínuo:** nenhum pedido de transcrição com `text_chars` ≤ 3 chega ao servidor.
5. **Reprodução:** «Ouvir» a resposta: `/v1/speech/synthesize` 200 e áudio ouvido pelo operador
   (confirmação verbal).
6. **Latências a registar** (segundos): transcrição, primeira resposta do chat, síntese.

## Decisões a partir do resultado
- Se o modo manual passa e o contínuo falha, o defeito está no VAD/captura contínua: medir `bytes_in` e a duração e só
  então ajustar o limiar ou o pre-roll.
- Se o modo manual também falha com `bytes_in` pequeno, o problema está na captura do browser ou do dispositivo
  (permissões, dispositivo errado, AGC).
- Se `bytes_in` é normal e `text_chars` é baixo, o problema está no STT: comparar com o mesmo áudio sintético no INT01.
- Nenhum limiar é alterado sem estes números.
