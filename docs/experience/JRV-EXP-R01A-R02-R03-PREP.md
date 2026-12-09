# RIGHTWARE — JARVIS Experience Engineering
## JRV-EXP-R01-A / R02 / R03-PREP — relatório consolidado e handoff

**Data:** 09/12/2026 · **Meta:** demonstração antes das 16h00 (Africa/Maputo)  
**Estado:** investigação documental concluída; anatomia local parcialmente bloqueada; direcção artística candidata, não aprovada.  
**Autoridade:** operador autorizou R01-A, R02 e R03-PREP; posteriormente pediu publicação deste relatório no repositório. Sem autorização de implementação.

## 1. Resumo executivo e HANDOFF-FIRST

- Repositório histórico: rightware-corporations/jarvis-v2.0; branch integration/jrv-b6-private-access-20261123; HEAD confirmado 43bf0b835aceecdde9498f5fd0b3f51e3d45c468.
- HANDOFF histórico recuperado (5383 linhas; revisão estrutural e entradas recentes; não leitura semântica exaustiva). CI histórica run 48085620591 PASS, não prova Dodaios.
- O operador seleccionou Dodaios 6.1.1, não OpenJarvis, para esta entrega. Python 3.14, conversação NVIDIA Nemotron funcional, voz GPT Live temporária, DDGS directo funcional, porta privada 47821, aproximadamente 4,48 GiB livres: informações do operador, não medidas nesta sessão. Preservar patch HTTPX/HTTPX2 e lançador existentes. OpenRouter, pesquisa integrada, Railway e demais integrações são responsabilidade do outro agente.
- Recomendação: começar por tema/design nativo e Look personalizado, com Canvas 2D/SVG, em vez de reconstruir o frontend. Manter gestão nativa de janelas, conversação e ferramentas. Se o mecanismo nativo for insuficiente, recuperar a fonte 6.1.1 e alterar apenas frontend numa área isolada após aprovação.
- Não foi alterado runtime, autenticação, backend, fornecedores, credenciais, dependências ou serviços. Zero utilização de Codex.

## 2. Reconciliação R01-A

### 2.1 Proveniência e anatomia
Fonte: https://pypi.org/project/dodaios/6.1.1/ — publicação de 07/12/2026, licença Apache-2.0, atestação de publicação GitHub Actions.
- Commit de publicação: d056cbddd8047b6ca87bd683ab72a433bf60cc0a.
- sdist: dodaios-6.1.1.tar.gz, 51,4 MB; SHA256 7e1a358b77cd589cc71791618371a67c95864fcd53420c8034ebb7386b7a3ced.
- wheel: dodaios-6.1.1-py3-none-any.whl, 54,2 MB; SHA256 4d105acc879ed9ab647637088fea64840dd75ed69c095b6b565eb056a8e58940.
- Conector GitHub upstream devolveu 404; acesso directo à fonte da revisão não confirmado. Não inferir indisponibilidade global. Não descarregámos nem extraímos o sdist nesta sessão; checksums são publicados, não medidos localmente.
- Documentação upstream indica React/Vite em dodaios/ui/web/frontend/src/, backend Python/FastAPI, comunicação HTTP/WS; catálogos JSON de localização. A árvore instalada, package.json, rotas, assets, hooks, contratos e versão efectiva não foram inspeccionados no Codespace. Não assumir que o wheel inclui fonte TSX.
- Fontes: https://github.com/Dodaios/Dodaios ; https://github.com/Dodaios/Dodaios/blob/main/CONTRIBUTING.md ; https://github.com/Dodaios/Dodaios/blob/main/pyproject.toml ; https://github.com/Dodaios/Dodaios/releases ; https://dodaios.github.io/ (documentação/index pesquisado; alguns ficheiros não abriram).
- A documentação indexada mostra uma área Designs que altera cores e fundos globalmente; confirmar se existe em 6.1.1 instalada. Não prometer importação de temas ou edição de catálogo sem inspeccionar suporte real.

### 2.2 Descoberta prioritária: Looks
Guia oficial: https://dodaios.ai/blog/build-a-small-dodaios-look/ (escrito contra 6.0.0, publicado 04/12/2026).
- Formato dodaios-look/1; pacote com ID próprio, look.json, página HTML de entrada e imagem de pré-visualização.
- O host fornece estados e níveis; o Look não precisa de abrir microfone. A página sinaliza look:ready; recebe look:state, look:levels e look:init (preferência de movimento reduzido). Estados desconhecidos devem degradar para idle visual, não afirmar que a operação está disponível.
- Frame sem acesso de rede; empacotar tudo localmente. Guia 6.0.0 refere 25 MiB extraídos e 300 ficheiros; notas posteriores mencionam 64 MB para determinados packs 3D. Aplicar orçamento próprio muito inferior e validar limites reais em 6.1.1.
- Guia de formato: https://github.com/Dodaios/Dodaios/blob/v6.0.0/docs/looks.md ; exemplo: https://github.com/Dodaios/Dodaios/tree/v6.0.0/dodaios/ui/looks/builtin/pulse-ring . Os links estão documentados pelo blog, mas a leitura directa falhou. Não inventar campos ou payloads adicionais.
- Looks pode personalizar o avatar/orb; não prova controlo do shell, branding, navegação ou idioma. Usar Design + Look + locale nativos, e source patch só para lacunas comprovadas.
- Manter atribuições e licença upstream; não remover marcas/avisos legalmente exigidos. Verificar direitos do nome e identidade antes da comercialização.

### 2.3 Diagnóstico local obrigatório (não executado)
Executar em segundo terminal do Codespace, sem parar o serviço, sem importar dodaios, sem abrir configs, ambiente de processos ou credenciais. Emitir apenas metadados de distribuição e caminhos de recursos públicos.

```bash
(
date -Iseconds
df -h /workspaces "$HOME"
free -h
node --version 2>/dev/null || true
npm --version 2>/dev/null || true
git -C /workspaces/jarvis-v2.0 rev-parse HEAD
ss -ltn | grep ':47821' || true
P="$HOME/.rightware/rescue/personaljarvis-env/bin/python"
"$P" -I -B - <<'PY'
from importlib.metadata import distribution, PackageNotFoundError
from pathlib import Path
from collections import Counter
import json, hashlib
for name in ("dodaios", "personal-jarvis"):
    try: d = distribution(name)
    except PackageNotFoundError:
        print(name, "NOT_INSTALLED"); continue
    print(name, d.version, d.metadata.get("License-Expression"))
    files = [f for f in (d.files or []) if any(k in str(f).lower() for k in (
        "/ui/web/", "/ui/looks/", "/ui/orb/", "/locales/", "/i18n/",
        "/themes/", "/designs/", "/avatars/", "christmas", "xmas", "holiday"))]
    print("FILES", len(files), "TYPES", dict(Counter(Path(f).suffix for f in files)))
    print("SOURCE", sum(Path(f).suffix in (".tsx",".jsx",".ts") for f in files))
    for f in files:
        s = str(f); p = Path(d.locate_file(f))
        if p.name in ("package.json", "package-lock.json", "look.json", "index.html", "vite.config.ts") or any(k in s.lower() for k in ("locale", "theme", "design", "christmas", "pulse-ring", "look.json")):
            print("PATH", s)
        if p.name == "package.json" and p.is_file():
            x = json.loads(p.read_text())
            print("SCRIPTS", sorted(x.get("scripts",{})), "DEPS", sorted(x.get("dependencies",{})))
        if p.is_file() and p.suffix in (".js",".css",".html") and "/dist/" in s:
            print("BUNDLE", s, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
PY
)
```

Gate: verificar versão, schema de Look, Design/locale, footprint de build, acessibilidade do frontend headless e contrato real dos estados. Se fonte necessária e Git indisponível, descarregar apenas sdist oficial num directório de laboratório após autorização, verificar hash, listar membros e extrair apenas caminhos frontend necessários sem reinstalar. Inspeccionar lockfile antes de npm ci; nenhuma instalação nesta fase. Preservar runtime original.

## 3. R02 — catálogo verificável

Investigação Web de 09/12/2026, URLs documentais e repositórios. Não foram executados benchmarks nem todas as demos interactivas; custos B/M/A são estimativas qualitativas (baixo/médio/alto). Licenças de bibliotecas não cobrem automaticamente assets ou exemplos de terceiros. Nenhum código externo copiado.

| ID / finalidade | Referência e URL | Tecnologia, visual e interacção | Licença / reutilização | Complexidade e decisão |
|---|---|---|---|---|
| V01 Presença | [Lusion V3](https://www.awwwards.com/sites/lusion-v3) | WebGL, formas 3D, profundidade, scroll e transições cinematográficas | Sem licença de código verificada; inspiração | A; materiais e composição, não importar |
| V02 Presença | [Iridescent.AI](https://webflow.com/made-in-webflow/website/iridescent-ai) | Webflow/Spline, material iridescente, objecto interactivo e entrada narrativa | Clone disponível não equivale a autorização comercial de assets | M/A; inspiração |
| V03 Presença | [Spline events](https://docs.spline.design/interaction-states-events-and-actions/concepts/events-interactivity) | Estados, triggers de rato/teclado, transições de objectos 3D | Termos próprios, exportação/asset por validar | M/A; modelo conceptual, sem serviço |
| V04 Voz | [Codrops — Audio-reactive particles](https://tympanus.net/codrops/2023/12/19/creating-audio-reactive-visuals-with-dynamic-particles-in-three-js/) | Three.js, partículas por frequências e tempo musical | [Código](https://github.com/tgcnzn/Interactive-Particles-Music-Visualizer), licença do exemplo por confirmar | M/A; adaptar princípio a níveis reais, não usar música |
| V05 Presença | [Three.js points/billboards](https://threejs.org/examples/#webgl_points_billboards) | WebGL, sprites/partículas orientados à câmara | [MIT engine](https://github.com/mrdoob/three.js), assets específicos verificar | M; fase posterior |
| V06 Presença | [R3F examples](https://github.com/pmndrs/react-three-fiber/blob/master/docs/getting-started/examples.mdx) | React/Three.js, composição de cena, HTML com oclusão, pointer | [MIT renderer](https://github.com/pmndrs/react-three-fiber), exemplos individualmente verificar | M/A; fase posterior, sem GPU garantida |
| V07 Presença | [Protean Clouds](https://www.shadertoy.com/view/3l23Rh) | GLSL raymarching, ruído volumétrico, movimento de câmara | CC BY-NC-SA 3.0 conforme [port e cabeçalho](https://godotshaders.com/shader/protean-clouds-2/); original bloqueado | A; inspiração apenas, NÃO copiar |
| V08 Voz | [LiveKit React starter](https://github.com/livekit-examples/agent-starter-react) | React/Next.js, sessão de voz, transcript, barras/onda/aura | MIT starter conforme https://docs.livekit.io/frontends/start/starter-apps/ | B/M; reutilizar padrões, não SDK/provider |
| V09 Voz | [LiveKit Audio Visualizer](https://docs.livekit.io/frontends/agents-ui/audio-visualizer/prebuilt/) | Componente reactivo a track e estado, feedback de áudio | Verificar licença da versão do componente antes de copiar | B/M; replicar padrão por Look levels |
| V10 Voz | [MDN Web Audio visualisations](https://developer.mozilla.org/en-US/docs/Web/API/Web_Audio_API/Visualizations_with_Web_Audio_API) | AnalyserNode/Canvas, espectro e forma de onda, demo Voice-change-O-matic | Verificar licença de código/atribuição do exemplo | B; referência técnica; não capturar microfone adicional |
| V11 Arquitectura | [daedalOS](https://github.com/DustinBrett/daedalOS), [demo](https://dustinbrett.com) | React/Next, desktop, janelas, menus, ficheiros, aplicações | MIT repo; assets/apps terceiros verificar | A como sistema, B como padrão; preservar shell Dodaios |
| V12 Arquitectura | [Apple Spatial Layout](https://developer.apple.com/design/human-interface-guidelines/spatial-layout/) | Hierarquia espacial, volumes, profundidade, foco | Documentação; não copiar recursos Apple | M; princípios de layout, sem XR |
| V13 Arquitectura IA | [Open WebUI](https://github.com/open-webui/open-webui) | Interface multimodelo, conversas e ferramentas | [Licença com restrições de branding](https://github.com/open-webui/open-webui/blob/main/LICENSE) | M/A; inspiração apenas |
| V14 Motion | [GSAP Flip](https://gsap.com/docs/v3/Plugins/Flip/) | Animação FLIP entre layouts, movimento e redimensionamento | [Licença própria GSAP](https://gsap.com/community/standard-license/); confirmar termos aplicáveis | B/M; não adicionar hoje |
| V15 Motion | [Motion layout animations](https://motion.dev/docs/react-layout-animations) | React, transições de layout, elementos partilhados, presença | [MIT](https://github.com/motiondivision/motion) | B/M; reutilizar apenas se já instalado |
| V16 Motion | [Motion reduced motion](https://motion.dev/docs/react-use-reduced-motion) | Hook e preferência de movimento reduzido | MIT biblioteca | B; aplicar equivalente CSS nativo |
| V17 Identidade | [Inter](https://github.com/rsms/inter) | Tipografia legível, variável, hierarquia e densidade | SIL OFL; manter avisos e nomes reservados | B; preferir fonte já instalada/system |
| V18 Integração | [Dodaios Looks](https://dodaios.ai/blog/build-a-small-dodaios-look/) | Manifesto, iframe isolado, estados e níveis de voz | Apache-2.0 distribuição 6.1.1; licença do exemplo exacto ainda validar | B/M; caminho preferencial |

## 4. R03-PREP — quatro conceitos originais (não oficiais)

Todos preservam janelas, aplicações e navegação nativa, não simulam operações; a maquete HTML é independente, sem sessão real. Componentes reutilizáveis abaixo significam padrões ou componentes já instalados, não importações automáticas.

### A — Presence
- Identidade: obsidiana/grafite, verde mineral, titânio; Inter ou system sans. Campo de filamentos orgânicos, espaço negativo, conversa central, voz junto do compositor. Rail nativo abre ambientes, conversa expandida e painéis apenas quando necessários.
- Motion: amplitude por nível recebido, transição discreta por estado, repouso estático. V01/V04/V05/V08/V18. Canvas 2D ou SVG próprio; tokens nativos.
- Custo baixo; viabilidade hoje alta se Looks/Design suportados. Redesign estrutural completo não incluído.

### B — Spatial Intelligence
- Identidade: grafite, violeta mineral, prata; system sans. Prisma lamelar, janelas agrupadas por contexto, profundidade por sobreposição e foco; conversa em janela própria e voz persistente.
- Motion: entrada/saída com opacity/transform, foco sem deslocamento de conteúdo essencial. V02/V03/V06/V11/V12/V15. Reutilizar gestão nativa de janelas, não motor 3D.
- Custo médio, complexidade alta; hoje apenas tema/Look parcial; navegação espacial posterior.

### C — Operational Intelligence
- Identidade: carvão, âmbar e cinzento claro; sans e monospace para recibos. Espectro linear e consola de operações, autorizações e resultados verificáveis. Voz e conversa persistentes; centro de comando usa superfícies nativas.
- Motion: sinais discretos só quando evento real, estados críticos com texto. V09/V10/V11/V13/V14/V18. Preservar recibos e autorização real.
- Custo baixo/médio, complexidade média/alta pela integração de estados. Hoje apenas identidade/Look e composição não invasiva.

### D — Quiet Atlas
- Identidade: papel mineral, marfim, verde-floresta e tinta escura; sans editorial com títulos sóbrios. Topografia orgânica em vez de orb; foco na leitura, conversa e documentos. Janelas nativas e voz discreta.
- Motion: poucas transições, linhas de contorno reagindo apenas ao áudio. V07 (inspiração sem copiar), V10/V12/V16/V17/V18.
- Custo baixo, viabilidade hoje alta. Alternativa para computadores modestos e sessões prolongadas.

### Wireframes (esquemáticos; não constituem funcionalidade)
```text
PRESENCE                      SPATIAL INTELLIGENCE
+-----------------------+     +-----------------------+
| JARVIS  [estado real] |     | JARVIS   [estado real]|
|Rail|                  |     |Rail| [Workspace]      |
|    |   campo          |     |    |      [Conversa]  |
|    |   filamentos     |     |    | [prisma / voz]   |
|    |   conversa      |     |    | [painel contexto]|
|    | [Mensagem | Voz] |     |    | [Mensagem | Voz]|
+-----------------------+     +-----------------------+
OPERATIONAL INTELLIGENCE      QUIET ATLAS
+-----------------------+     +-----------------------+
| JARVIS  [estado real] |     | JARVIS   [estado real]|
|Rail| Operações        |     |Rail|  topografia      |
|    | Autorizações     |     |    |  Espaço pessoal  |
|    | Recibos / voz    |     |    |  conversa/leitura|
|    | [Mensagem | Voz] |     |    | [Mensagem | Voz]|
+-----------------------+     +-----------------------+
```
Maquete HTML comparativa produzida em conversa: JRV-EXP-R03-Concept-Lab.html (ficheiro separado). Teste Chromium real local com conteúdo HTML em memória: 1440x900 e 390x844; em cada viewport, 5 selecções (todos + 4 individuais) passaram; 0 overflow horizontal, 0 pageerror, 0 pedidos HTTP(S). Navegação file:// bloqueada pelo ambiente de testes; set_content usado para teste da maquete. Não é teste do runtime, não é look instalável, não demonstra voz, pesquisa ou execução. Capturas disponíveis separadamente na conversa.

## 5. Matriz de selecção

Escala 0–10, pesos fornecidos pelo operador; pontuação de engenharia estimada, sem teste com Issa. Total = soma de nota x peso.

| Conceito | Identidade 25% | UX 20% | Preservação 20% | Desempenho 15% | Hoje 15% | Manutenção 5% | Total /10 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Presence | 8,5 | 9 | 9 | 9 | 9 | 9 | 8,88 |
| Spatial Intelligence | 9 | 8,5 | 8 | 7 | 5 | 7 | 7,70 |
| Operational Intelligence | 8 | 8 | 8,5 | 9 | 7 | 8 | 8,10 |
| Quiet Atlas | 8 | 8,5 | 9 | 9,5 | 9 | 9 | 8,73 |

Recomendação: Presence para demonstração, mantendo Quiet Atlas como variante leve futura e a organização nativa de janelas. Operational/Spatial são evoluções futuras; não trocar o shell por interface de chat. A decisão final pertence ao operador. As pontuações podem mudar após verificar o contrato e medir o navegador.

## 6. Arquitectura e plano de alterações

Fluxo: host Dodaios (sessão/áudio/estado reais) -> ponte nativa Look -> renderer visual isolado -> representação gráfica. Design/tema/locale nativos aplicam-se separadamente ao shell. Backend/autenticação/fornecedores intactos.

### Plano por ficheiro (condicional, não paths instalados confirmados)
| Artefacto candidato | Alteração | Gate |
|---|---|---|
| look.json | ID único e manifesto oficial | Validar schema 6.1.1 |
| index.html | Entrada e label acessível | Confirmar sandbox e protocolo |
| presence.js (nome proposto) | Canvas/SVG, lifecycle e tratamento de estados | Validar payloads do host e origem/conteúdo de eventos |
| presence.css (nome proposto) | Tokens, contraste, reduced motion | Teste desktop/mobile |
| preview.png | Arte original e identificação | Validar formato/tamanho |
| DESIGN/tema nativo (caminho a descobrir) | Identidade e decoração sazonal desactivada | Verificar suporte sem alterações de fonte |
| Catálogo pt-PT (caminho a descobrir) | Localização e registo de idioma | Confirmar i18n e fallback |
| Shell/componentes React reais (paths pendentes) | Apenas branding/ajustes não suportados nativamente | Fonte exacta, lockfile, build isolado, aprovação |

Estado visual: disponibilidade só com evidência de sessão; ouvir/responder a partir dos eventos de voz; pesquisar/executar/delegar apenas quando existir contrato real correspondente; autorização bloqueia movimento de execução; conclusão só após recibo; erro/offline visíveis em texto; desconhecido = representação neutra. Nível escalar não é espectro real. Não gerar FFT fictício, não solicitar microfone próprio. Smoothing, clamp e decaimento do nível quando ausente; rejeitar mensagens fora do contrato; não criar chamadas de rede, tool hooks ou handlers privilegiados.

### Estratégia de desempenho
CSS (transform/opacity) para transições, SVG estático para ícones/fallback, Canvas 2D para filamentos com limite de elementos; WebGL/Three/R3F só depois de medição. Limitar DPR a 1–1,5 no modo leve, 30 FPS como tecto inicial e 60 FPS como meta opcional normal; suspender frames em background/oculto/idle. Movimento reduzido: estático com indicação de estado. Budget proposto Look < 250 KiB, sem dependências novas/CDN. Estes são alvos, não resultados.

### Tradução
Inventariar catálogo actual e chave/locale registry; se pt-PT existe, reutilizar e corrigir; se não, criar via extensão nativa ou fonte isolada após autorização. Preservar interpolação, plural, placeholders, IDs e nomes de modelos. Separar mensagens de backend que necessitam coordenação.
Glossário: Settings = Configurações; Workspace = Espaço de trabalho; Listening = A ouvir; Thinking = A processar; Speaking = A responder; Pending approval = A aguardar autorização; Tools = Ferramentas; Memory = Memória; New conversation = Nova conversa; Files = Ficheiros; Save = Guardar; Download = Descarregar; Delete = Eliminar. Prioridade: navegação, chat, voz, configurações, autorização, erros, modelos, agentes, aplicações. Não reescrever bundles minificados.

## 7. Validação e reversão

Após aprovação, obter baseline: versão e hashes do bundle/Look original, captura de UI, recursos e fluxo de acesso (sem URL privada ou credenciais no Git). Guardar backup visual controlado, não copiar DB ou configurações com segredos. Preferir instalar/seleccionar Look através de mecanismo nativo autorizado, reversível por selecção do original; se build necessário, artefacto separado e swap controlado só com integração.
- G1: pack carrega, ready, estado conhecido/desconhecido, ausência de nível, desconexão; zero pedidos de rede, zero permissões extra.
- G2: conversa textual com NVIDIA funcional, voz actual, transcrição/resposta, estado real sincronizado; verificar com agente de integração, não alterar modelos.
- G3: janelas, navegação, aplicações, definições, memória, ferramentas e autorização permanecem acessíveis; não executar efeitos externos sem aprovação.
- G4: idioma pt-PT, textos longos, focus/teclado, 390/768/1440 px, contraste AA para texto normal, modo leve e reduced motion; medição de frame time, CPU/RAM, sem pressupor GPU.
- G5: erros e offline honestos, nenhuma regressão de acesso/privacidade. Se build: lockfile original, testes upstream, build, hash e smoke real; não alegar PASS sem evidência.
- Reversão: seleccionar Design/Look/idioma original; se houve integração de bundle, restaurar o bundle original verificado com agente responsável e smoke. Se bloqueio crítico ou regressão de voz/conversa, demonstração usa UI original. Nada de desinstalar/reinstalar.
- Prazo: executar primeiro diagnóstico, depois aprovação de Presence e validação de Look/Design, só então personalização mínima e smoke coordenado. Caso não haja margem para build, não iniciar reconstrução. Não prometer conclusão antes das 16h sem evidência.

## 8. Mensagem para o agente de integração
Leia este relatório como referência de Experience Engineering, não como autorização para alterar motor. Fundação actual Dodaios 6.1.1. A estratégia proposta é Design + Look + locale nativos. Precisamos de inventário sanitizado de Looks, Designs, idioma e build, esquema e eventos reais, hashes do bundle e validação de navegação/voz/conversação após futura alteração. Preservar NVIDIA, patch HTTPX2, autenticação, porta privada, runtime e funcionalidades. Sem rede/CDN adicional, sem nova captura de áudio, sem APIs pagas. Sem alteração activa até escolha do operador.

## 9. HANDOFF-LAST
- PASS: acesso ao repo histórico e HEAD; proveniência pública; investigação documental de 18 referências; 4 direcções, wireframes e teste de maquete isolada.
- PARTIAL: R01-A (instalação local não observada); R02 (demos externas não testadas individualmente); R03-PREP (sem aprovação de arte).
- BLOCKED: conector GitHub upstream 404, guia de formato directo inacessível, ausência de output local. Fonte sdist identificada mas não recuperada/extractada.
- NOT RUN: integração de Look, personalização activa, build Dodaios, testes reais de voz/chat/ferramentas, medição FPS/CPU, testes de dispositivo Issa.
- Decisão de publicação: usar exclusivamente a branch documental research/jrv-exp-r01-r02-20261209 já existente; sem merge, main/develop/integration intactas. Documento e checkpoint de HANDOFF apenas; nenhuma dependência ou código de produto alterados.
- Próximo gate: operador envia inventário local e selecciona conceito; coordenar agente de integração; autorização separada para E01–E03. 
