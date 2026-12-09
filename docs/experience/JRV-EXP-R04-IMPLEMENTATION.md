# JRV-EXP-R04 — implementação isolada e gate de integração
Data 09/12/2026 · JARVIS — Issa Personal Edition · RIGHTWARE

## Estado e âmbito
HANDOFF-FIRST: relatório R01A/R02/R03-PREP recuperado integralmente (blob eee72540fb784888d119db02789803188786c0dc); baseline documental 108e031905ff8d00cde3f04938e6d21fb207c9c8; integração histórica 43bf0b835aceecdde9498f5fd0b3f51e3d45c468. Direcção seleccionada para R04: Presence + organização espacial nativa + indicações operacionais reais. Branch isolada feat/jrv-experience-issa criada a partir do checkpoint documental, não de uma fonte Dodaios presumida. Nenhum ficheiro da instalação activa modificado.

## Artefactos
- ops/experience/r04-preflight.sh: inventário de distribuição instalada e ficheiros públicos de UI; não importa Dodaios, não instala, não reinicia, não lê configurações do utilizador. Produz evidência privada em ~/.rightware/rescue/experience-evidence. Execução no Codespace pendente.
- experience/r04/presence.mjs: renderer Canvas2D autónomo, sem dependências e sem rede; blob e001749a1c78bbf2a851871210940d5ede6d944f, igual ao ficheiro testado. Não é Look instalável nem adaptador de eventos. Nenhuma ligação ao host inventada.
- Capturas desktop/mobile e teste Python/Playwright estão disponíveis separadamente nesta conversa; capturas identificadas como teste isolado, não screenshots do JARVIS real.

## Identidade e aplicação nativa
Tokens propostos para Design: fundo #080B10, superfície #111820, contraste #CDD5DA, accent #A5D6C3, autorização #D6AE72, erro #F0A0A4. Tipografia system-ui. Preservar janelas, aplicações, rotas, navegação, controlos e atribuições upstream. Se a interface expuser controlos nativos para Design, decoração sazonal e nome de apresentação, registar valores originais e usar apenas essas preferências visuais (não mudar wake word, persona, fornecedor, permissões ou configuração de runtime). Caso controlo não exista, não editar bundle minificado.
Locale: seleccionar pt-PT se suportado; não confundir pt-BR com pt-PT. Se inexistente, inventariar catálogo e registry, preparar patch de fonte isolado mantendo chaves, plural, interpolação e fallback. Renderer já contém rótulos PT-PT; tradução do shell NÃO aplicada.

## Contrato gráfico próprio, não contrato upstream
createPresence(canvas, label, {light}) -> setState(normalizedState), setLevel(normalizedScalar), setLight(bool), destroy().
Estados semânticos aceites: unknown, idle, listening, processing, speaking, executing, authorization, error, offline. Estado inicial e não reconhecido: unknown ("Estado indisponível"), não alegar disponibilidade. Níveis finitos [0,1], apenas ouvir/falar, clamp, decaimento em 550 ms. Não captar microfone. Processing/executing só podem ser chamados pelo futuro adaptador após confirmação de evento nativo correspondente. Não inferir autorização/execução a partir de voz, animação, texto ou tempo. Ausência de eventos de operação = manter essa informação no shell nativo, não simular.
Light: 10 filamentos em vez de 24; DPR máximo 1 em vez de 1.5; loop animado nominal 30/60 FPS (não benchmark), respeito por reduced motion, suspensão document.hidden. Recepção de níveis invoca redraw imediato; frequência total ainda deve ser medida no host. Não foi medida utilização CPU ou GPU.
O guia oficial https://dodaios.ai/blog/build-a-small-dodaios-look/ refere look:ready/state/levels/init em 6.0.0. Manifesto, payload, transporte e regras exactas de 6.1.1 não confirmados. Links directos para fonte/example falham. PyPI 6.1.1 confirmado; tentativa de acesso a PyPI JSON a partir do laboratório falhou por DNS; nenhum pacote descarregado. Não fabricar manifesto/importação. Não expor listener público.

## Evidência efectivamente observada
Node --check PASS. Chromium local (Playwright set_content, import exact module como data URL) em 1440x900 normal e 390x844 reduced-motion/light. Cada viewport: 10 verificações de rótulo (9 estados e entrada inválida __proto__), rejeição de nível fora de estado vocal e NaN, aceitação de nível válido, decaimento visível, ausência de overflow, destroy concluído, 0 pageerror, 0 HTTP(S). Não é teste de payload upstream, browser autenticado ou runtime. Capturas mostram estado neutro e rótulo explícito de laboratório. Não foi medida taxa de frames. Bash preflight ainda não executado localmente nem no Codespace.

## Aplicação e reversão
1. Executar preflight no segundo terminal; não fazer checkout nem git pull na branch activa. Enviar OUTPUT sanitizado.
2. Inspeccionar manifestos built-in, código público do Pulse Ring, bridge e locale. Se bundle não contiver fonte suficiente, obter sdist exacto com checksum publicado apenas em laboratório isolado, sem reinstalação, mediante capacidade disponível.
3. Após contrato confirmado, criar adapter mínimo validado, manifesto e preview conforme exacta versão; validar com fixtures dos eventos observados. Importar pela UI nativa apenas se mecanismo suportado; não escrever directamente na instalação.
4. Guardar valores originais de Design/Look/idioma; aplicar alterações visuais nativas reversíveis, sem mudança de fornecedores ou auth. Para reverter, voltar a seleccionar valores originais; se mecanismo não oferece reversão verificável, parar.
5. Smoke coordenado no JARVIS real: conversa NVIDIA, voz, janelas e apps, navegação/settings, ferramentas e autorizações sem executar efeitos não autorizados, mobile/desktop, estado/áudio real, offline/erro, contraste e modo leve. Capturas sanitizadas. Falha crítica -> seleccionar interface original.
6. Sem suporte real ou tempo para validação, demonstrar UI original funcional em vez de comprometer runtime.

## Gate actual
PASS: recuperação relatório, branch isolada, criação de inventário, renderer versionado, testes isolados.
BLOCKED: anatomia local e ligação aos eventos, Design/Look/locale nativos, ausência de acesso ao Codespace.
NOT RUN: aplicação ao JARVIS, remoção de neve, tradução shell, validação NVIDIA/voz/ferramentas/navegação no runtime, capturas da aplicação real.
Próximo passo único: executar preflight e transmitir evidências; depois completar pacote e adapter com base no contrato real. Nenhuma nova aprovação estética necessária dentro do âmbito R04; mudanças fora de âmbito requerem coordenação.
