"use strict";
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const ler = (k, padrao) => { try { return JSON.parse(localStorage.getItem(k)) ?? padrao; } catch { return padrao; } };
const gravar = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
const semAcento = s => String(s || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
// Defesa em profundidade contra XSS: mesmo escapando o texto, URL de feed
// só entra se for http/https (nada de javascript:/data:) e cor só se for hex.
const urlSegura = u => { try { const x = new URL(String(u || "")); return ["http:", "https:"].includes(x.protocol) ? x.href : ""; } catch { return ""; } };
const corSegura = c => /^#[0-9a-f]{3,8}$/i.test(c || "") ? c : "#444";
// Códigos emitidos pelo coletor (PAISES em coletar.py) -> nome exibido.
const PAISES_NOMES = { BR: "Brasil", US: "EUA", CN: "China", RU: "Rússia", UA: "Ucrânia", IL: "Israel",
  PS: "Palestina", IR: "Irã", AR: "Argentina", VE: "Venezuela", GB: "Reino Unido", DE: "Alemanha",
  FR: "França", ES: "Espanha", IT: "Itália", PT: "Portugal", CU: "Cuba", CA: "Canadá", AU: "Austrália",
  JP: "Japão", KR: "Coreia do Sul", KP: "Coreia do Norte", IN: "Índia", MX: "México", CO: "Colômbia",
  CL: "Chile", PE: "Peru", ZA: "África do Sul", TR: "Turquia", QA: "Catar", SA: "Arábia Saudita",
  EG: "Egito", LB: "Líbano", SY: "Síria", AF: "Afeganistão", PK: "Paquistão", TW: "Taiwan",
  UE: "União Europeia", OM: "Oriente Médio", AL: "América Latina", AFR: "África", ASI: "Ásia", EUR: "Europa" };
const nomePais = cod => PAISES_NOMES[cod] || cod;

let dados = { itens: [], fontes: [], atualizado: null };
let aba = "inicio", tema = "todos", lang = "todos", fonte = "", categoria = "", pais = "", busca = "", limite = 15;
let salvos = ler("fl-salvos", []), curtidos = ler("fl-curtidos", []);
let curtidosItens = ler("fl-curtidos-itens", []);
let lidos = ler("fl-lidos", []), fontesOff = ler("fl-fontes-off", []);
const visitaAnterior = ler("fl-ultima-visita", null);
let novidadesFechadas = false, resumoAberto = false;
const gruposAbertos = new Set(), resumosAbertos = new Set();

const SIGLAS = { "Agência Brasil": "AB", "BBC News Brasil": "BBC", "BBC World": "BBC", "DW Brasil": "DW",
  "DW English": "DW", "Câmara dos Deputados": "CD", "Senado Notícias": "SF", "The Guardian": "G",
  "NPR World": "NPR", "Al Jazeera": "AJ", "g1": "g1", "Folha de S.Paulo": "FSP", "Prensa Latina": "PL",
  "ONU News Português": "ONU", "ONU News English": "UN", "Agência Pública": "AP", "Nexo Jornal": "NX",
  "Poder360": "P360", "InfoMoney": "IM", "Mongabay Brasil": "MB", "The Conversation Brasil": "TC",
  "The Conversation": "TC", "Vatican News": "VN", "CBC News": "CBC", "ABC News Austrália": "ABC",
  "PBS NewsHour": "PBS", "Sky News": "SKY" };
const sigla = n => SIGLAS[n] || n.split(/\s+/).map(p => p[0]).join("").slice(0, 3).toUpperCase();

const avatar = (nome, url, tag = "span") => { const u = urlSegura(url);
  return `<${tag} class="av">${esc(sigla(nome))}${u ? `<img src="${esc(u)}" alt="" referrerpolicy="no-referrer">` : ""}</${tag}>`; };
const conferirImagens = () => document.querySelectorAll(".midia img, .av img").forEach(img => {
  img.onerror = () => { const caixa = img.closest(".midia"); img.remove(); if (caixa) caixa.classList.add("sem-foto"); };
});

const ICONES = {
  curtir: cheio => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20s-7-4.6-9.3-9A5.2 5.2 0 0 1 12 6.4 5.2 5.2 0 0 1 21.3 11C19 15.4 12 20 12 20z" fill="${cheio ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>`,
  enviar: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 3 10 14M21 3l-7 18-4-7-7-4z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>`,
  salvar: cheio => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-6-4-6 4z" fill="${cheio ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>`,
};

let toastTimer;
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg; t.classList.add("on");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove("on"), 2400);
}

function quando(iso) {
  if (!iso) return "data não informada";
  const min = Math.max(0, Math.round((Date.now() - new Date(iso)) / 60000));
  const rel = min < 1 ? "agora" : min < 60 ? `há ${min} min` : min < 1440 ? `há ${Math.floor(min / 60)} h` : `há ${Math.floor(min / 1440)} d`;
  const abs = new Date(iso).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }).replace(", ", ", ");
  return `${rel} · ${abs}`;
}

const porId = id => [...dados.itens, ...salvos, ...curtidosItens].find(x => x.id === id);
const outras = i => (i.relacionadas || []).map(porId).filter(Boolean);

function post(i, grupo) {
  const salvo = salvos.some(s => s.id === i.id), curtido = curtidos.includes(i.id), lido = lidos.includes(i.id);
  const aberto = resumosAbertos.has(i.id);
  const resumoLongo = (i.resumo || "").length > 180;
  const link = urlSegura(i.link) || "#", imagem = urlSegura(i.imagem);
  const paises = (i.paises || []).slice(0, 3).map(nomePais).join(", ");
  return `<article data-id="${esc(i.id)}" class="${lido ? "lido" : ""}" style="--c:${corSegura(i.cor)}">
    <div class="topo">${avatar(i.fonte, i.icone)}<div><b>${esc(i.fonte)}</b>
      <small>${esc(i.tipo)} · ${i.lang === "pt" ? "PT" : "EN"} · ${i.tema === "brasil" ? "Brasil" : "Mundo"}${paises ? " · " + esc(paises) : ""}${i.categoria ? " · " + esc(i.categoria) : ""}</small></div>
      ${lido ? `<span class="selo-lido">lida</span>` : ""}</div>
    ${i.aviso ? `<p class="alerta"><b>Aviso:</b> ${esc(i.aviso)}</p>` : ""}
    ${imagem
      ? `<a class="midia" href="${esc(link)}" target="_blank" rel="noopener noreferrer" data-ler="${esc(i.id)}" title="Ler na fonte">
           <img src="${esc(imagem)}" alt="" loading="lazy" referrerpolicy="no-referrer">
           <h2 lang="${esc(i.lang)}">${esc(i.titulo)}</h2></a>`
      : `<a class="compacto" href="${esc(link)}" target="_blank" rel="noopener noreferrer" data-ler="${esc(i.id)}" title="Ler na fonte">
           <h2 lang="${esc(i.lang)}">${esc(i.titulo)}</h2></a>`}
    <div class="acoes">
      <button data-acao="curtir" class="${curtido ? "on" : ""}" aria-label="Curtir" title="Curtir">${ICONES.curtir(curtido)}</button>
      <button data-acao="enviar" aria-label="Compartilhar" title="Compartilhar">${ICONES.enviar}</button>
      <button data-acao="salvar" class="${salvo ? "on" : ""}" aria-label="Salvar" title="Salvar">${ICONES.salvar(salvo)}</button>
      <a href="${esc(link)}" target="_blank" rel="noopener noreferrer" data-ler="${esc(i.id)}">Ler na fonte ↗</a></div>
    ${i.resumo ? `<p class="legenda ${aberto ? "aberta" : ""}" lang="${esc(i.lang)}">${esc(i.resumo)}</p>
      ${resumoLongo ? `<button class="mostrar" data-resumo="${esc(i.id)}">${aberto ? "mostrar menos" : "mostrar mais"}</button>` : ""}` : ""}
    ${grupo && grupo.length ? `<button class="outras" data-grupo="${esc(i.id)}" aria-expanded="${gruposAbertos.has(i.id)}">
        ${grupo.length + 1} fontes sobre este fato ${gruposAbertos.has(i.id) ? "▾" : "›"}</button>
      ${gruposAbertos.has(i.id) ? `<div class="comparar"><small>A combinação é automática, pelos títulos: confira se é o mesmo fato.</small>
        ${[i, ...grupo].map(o => `<a href="${esc(urlSegura(o.link) || "#")}" target="_blank" rel="noopener noreferrer" data-ler="${esc(o.id)}" style="--c:${corSegura(o.cor)}">${avatar(o.fonte, o.icone)}
          <span><small>${esc(o.fonte)} · ${esc(o.tipo)} · ${quando(o.data)}</small><b lang="${esc(o.lang)}">${esc(o.titulo)}</b>
          ${o.aviso ? `<em>Aviso: ${esc(o.aviso)}</em>` : ""}</span></a>`).join("")}</div>` : ""}` : ""}
    <time>${quando(i.data)}</time></article>`;
}

// Agrupa o mesmo fato: a matéria mais recente vira o cartão, as relacionadas
// presentes na lista atual entram no grupo e não se repetem no feed.
function agrupar(lista) {
  const ids = new Set(lista.map(i => i.id)), usados = new Set(), saida = [];
  for (const i of lista) {
    if (usados.has(i.id)) continue;
    const grupo = outras(i).filter(o => ids.has(o.id) && !usados.has(o.id) && o.id !== i.id);
    grupo.forEach(o => usados.add(o.id));
    usados.add(i.id);
    saida.push({ item: i, grupo });
  }
  return saida;
}

function filtrados() {
  const q = semAcento(busca.trim());
  return dados.itens.filter(i => !fontesOff.includes(i.fonte)
    && (tema === "todos" || i.tema === tema)
    && (lang === "todos" || i.lang === lang)
    && (!fonte || i.fonte === fonte)
    && (!categoria || i.categoria === categoria)
    && (!pais || (i.paises || []).includes(pais))
    && (!q || semAcento(`${i.titulo} ${i.resumo} ${i.fonte} ${i.categoria || ""}`).includes(q)));
}

function limparFiltros() {
  tema = lang = "todos"; fonte = categoria = pais = busca = ""; limite = 15;
  $("#busca").value = "";
}

function desenhar() {
  document.querySelectorAll("nav button").forEach(b => b.classList.toggle("on", b.dataset.aba === aba));
  const badge = $("#badge-salvos");
  badge.hidden = !salvos.length; badge.textContent = salvos.length;
  const inicio = aba === "inicio";
  $("#lateral").hidden = !inicio;
  // sem a lateral, o layout desktop vira uma coluna só (senão o main cai
  // na coluna de 264px da lateral e os cartões ficam espremidos)
  document.querySelector(".layout").classList.toggle("sem-lateral", !inicio);
  $("#proposta").hidden = !inicio;
  $("#resumo-dia").hidden = !inicio || !dados.itens.length;
  $("#novidades").hidden = true;
  $("#cabecalho-aba").innerHTML = "";
  $("#chips").innerHTML = "";
  $("#aviso").textContent = "";
  if (dados.atualizado) {
    const h = new Date(dados.atualizado).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
    $("#atualizado").textContent = `atualizado às ${h}`;
  }

  if (!inicio) return desenharAba();

  // stories: todas as fontes ligadas que têm notícia, na ordem da coleta
  const comNoticia = new Map();
  for (const i of dados.itens) if (!comNoticia.has(i.fonte)) comNoticia.set(i.fonte, i);
  $("#stories").innerHTML = [...comNoticia.entries()].filter(([n]) => !fontesOff.includes(n)).map(([n, i]) =>
    `<button data-fonte="${esc(n)}" class="${fonte === n ? "on" : ""}" style="--c:${corSegura(i.cor)}" title="${esc(n)}">${avatar(n, i.icone, "i")}<span>${esc(n)}</span></button>`).join("");

  const chip = (grupo, v, txt, atual) => `<button data-${grupo}="${v}" class="${atual === v ? "on" : ""}">${txt}</button>`;
  $("#filtros").innerHTML = `<h2 class="rotulo">Filtrar</h2><div class="linha-chips">`
    + chip("tema", "todos", "Tudo", tema) + chip("tema", "brasil", "Brasil", tema) + chip("tema", "mundo", "Mundo", tema)
    + chip("lang", "todos", "PT + EN", lang) + chip("lang", "pt", "Português", lang) + chip("lang", "en", "English", lang) + `</div>`;
  const contagemPaises = new Map();
  for (const i of dados.itens) for (const cod of i.paises || []) contagemPaises.set(cod, (contagemPaises.get(cod) || 0) + 1);
  const codigos = [...contagemPaises.keys()].sort((a, b) => contagemPaises.get(b) - contagemPaises.get(a));
  $("#paises").innerHTML = codigos.length ? `<h2 class="rotulo">Países e regiões</h2><div class="linha-chips">`
    + chip("pais", "", "Todos", pais)
    + codigos.map(cod => chip("pais", esc(cod), `${esc(nomePais(cod))} ${contagemPaises.get(cod)}`, pais)).join("") + `</div>` : "";
  const cats = [...new Set(dados.itens.map(i => i.categoria).filter(Boolean))].sort();
  $("#categorias").innerHTML = cats.length ? `<h2 class="rotulo">Categorias</h2><div class="linha-chips">`
    + chip("categoria", "", "Todas", categoria) + cats.map(c => chip("categoria", esc(c), esc(c), categoria)).join("") + `</div>` : "";

  // novidades desde a última visita
  if (visitaAnterior && !novidadesFechadas && !busca && !fonte && tema === "todos" && lang === "todos" && !categoria && !pais) {
    const novas = dados.itens.filter(i => i.data && new Date(i.data) > new Date(visitaAnterior)).length;
    if (novas) {
      $("#novidades").hidden = false;
      $("#novidades").innerHTML = `<span><b>${novas}</b> ${novas === 1 ? "notícia nova" : "notícias novas"} desde sua última visita.</span>
        <button data-fechar-novidades aria-label="Fechar">×</button>`;
    }
  }

  // resumo do dia: top 5 Brasil + top 5 mundo (mais recentes, sem repetir fato)
  const top = t => agrupar(dados.itens.filter(i => i.tema === t && !fontesOff.includes(i.fonte))).slice(0, 5);
  const listaResumo = grupo => grupo.map(({ item: i, grupo: g }) =>
    `<li><a href="${esc(urlSegura(i.link) || "#")}" target="_blank" rel="noopener noreferrer" data-ler="${esc(i.id)}" lang="${esc(i.lang)}">${esc(i.titulo)}</a>
     <small>${esc(i.fonte)}${g.length ? ` · +${g.length} fontes` : ""}</small></li>`).join("");
  $("#resumo-dia").innerHTML = `<button id="resumo-toggle" aria-expanded="${resumoAberto}">Resumo do dia <span>${resumoAberto ? "▾" : "›"}</span></button>
    ${resumoAberto ? `<div class="resumo-cols"><div><h3>Brasil</h3><ol>${listaResumo(top("brasil"))}</ol></div>
    <div><h3>Mundo</h3><ol>${listaResumo(top("mundo"))}</ol></div></div>` : ""}`;

  const lista = filtrados();
  const grupos = agrupar(lista);

  // chips dos filtros ativos + contador
  const ativos = [];
  if (fonte) ativos.push(["fonte", fonte]);
  if (tema !== "todos") ativos.push(["tema", tema === "brasil" ? "Brasil" : "Mundo"]);
  if (lang !== "todos") ativos.push(["lang", lang === "pt" ? "Português" : "English"]);
  if (categoria) ativos.push(["categoria", categoria]);
  if (pais) ativos.push(["pais", nomePais(pais)]);
  if (busca.trim()) ativos.push(["busca", `“${busca.trim()}”`]);
  $("#chips").innerHTML = ativos.map(([k, v]) => `<button class="chip-ativo" data-limpar="${k}" title="Remover filtro">${esc(v)} ×</button>`).join("")
    + `<span class="contador">${lista.length} ${lista.length === 1 ? "artigo" : "artigos"}</span>`;

  if (!lista.length) {
    $("#feed").innerHTML = `<div class="vazio"><p>Nenhuma notícia com esses filtros.</p>
      <button data-limpar-tudo>Limpar filtros</button></div>`;
    $("#mais").hidden = true;
  } else {
    $("#feed").innerHTML = grupos.slice(0, limite).map(({ item, grupo }) => post(item, grupo)).join("");
    $("#mais").hidden = grupos.length <= limite;
  }
  avisoDadoVelho();
  conferirImagens();
}

function avisoDadoVelho() {
  const gerado = dados.generated_at || dados.atualizado;
  if (gerado && Date.now() - new Date(gerado) > 2 * 3600e3) {
    const h = new Date(gerado).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
    $("#aviso").textContent = `Dados de ${h} — podem estar desatualizados.`;
  }
}

function desenharAba() {
  $("#mais").hidden = true;
  if (aba === "fontes") {
    const ok = dados.fontes.filter(f => f.estado === "ok" || (!f.estado && !f.erro)).length;
    $("#cabecalho-aba").innerHTML = `<h2>Fontes</h2><p class="sub">Nenhuma fonte é neutra. A lista é uma escolha editorial: compare em temas polêmicos.
      Toque numa fonte para ver só ela; use o interruptor para ligar/desligar.</p>
      <p class="sub"><b>${ok}/${dados.fontes.length} fontes ok</b> na última coleta.</p>`;
    $("#feed").innerHTML = `<div class="lista-fontes">` + dados.fontes.map(f => {
      const off = fontesOff.includes(f.nome);
      const regiao = f.escopo === "brasil" ? "Brasil" : f.escopo === "mundo" ? "Mundo" : "Brasil e mundo";
      const hora = iso => iso ? new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }) : "";
      const estado = f.estado || (f.erro ? "erro" : "ok");  // JSON antigo não tinha estado
      const saude = estado === "ok"
        ? `<span class="estado ok">● ok · ${f.quantidade} notícias${f.ultima_coleta_ok ? " · coleta das " + hora(f.ultima_coleta_ok) : ""}</span>`
        : estado === "sem-noticias"
          ? `<span class="estado">● sem notícias recentes${f.ultima_coleta_ok ? " · última ok às " + hora(f.ultima_coleta_ok) : ""}</span>`
          : `<span class="estado erro">● fora do ar na última coleta${f.erro ? " (" + esc(f.erro) + ")" : ""}${f.ultima_coleta_ok ? " · última ok às " + hora(f.ultima_coleta_ok) : ""}</span>`;
      return `<div class="fonte ${off ? "off" : ""}" style="--c:${corSegura(f.cor)}">
        <button class="fonte-info" data-ver-fonte="${esc(f.nome)}" title="Ver só ${esc(f.nome)}">${avatar(f.nome, f.icone)}
          <span><b>${esc(f.nome)}</b><small>${esc(f.tipo)} · ${f.lang.toUpperCase()} · ${regiao}</small>
          <small>${saude}</small></span></button>
        <button class="interruptor ${off ? "" : "on"}" data-alternar-fonte="${esc(f.nome)}" role="switch" aria-checked="${!off}"
          aria-label="${off ? "Ligar" : "Desligar"} ${esc(f.nome)}"><i></i></button></div>`;
    }).join("") + `</div>`;
    conferirImagens();
    avisoDadoVelho();
    return;
  }
  const ehSalvos = aba === "salvos";
  const lista = ehSalvos ? salvos : curtidosItens;
  $("#cabecalho-aba").innerHTML = `<h2>${ehSalvos ? "Salvos" : "Curtidos"}</h2>
    <p class="sub">${lista.length} ${lista.length === 1 ? "notícia" : "notícias"} · ficam só neste aparelho</p>
    ${lista.length ? `<button class="perigo" data-limpar-aba>Limpar tudo</button>` : ""}`;
  $("#feed").innerHTML = lista.length ? lista.map(i => post(i, outras(i))).join("")
    : `<div class="vazio"><p>${ehSalvos ? "Nenhuma notícia salva ainda. Toque no marcador de uma notícia para guardar aqui."
                                        : "Nenhuma notícia curtida ainda. Toque no coração de uma notícia."}</p>
       <button data-ir-feed>Ver o feed</button></div>`;
  conferirImagens();
  avisoDadoVelho();
}

async function carregar(manual) {
  const btn = $("#atualizar");
  btn.classList.add("girando"); btn.disabled = true;
  if (!dados.itens.length) $("#aviso").textContent = "Carregando…";
  try {
    const r = await fetch("noticias.json", { cache: "no-store" });
    if (!r.ok) throw new Error();
    const bruto = await r.json();
    dados = { schema_version: bruto.schema_version || 1,
              generated_at: bruto.generated_at || bruto.atualizado || null,
              atualizado: bruto.atualizado || bruto.generated_at || null,
              fontes: bruto.fontes || [], itens: bruto.itens || [] };
    // completa os curtidos antigos (só ids) com os dados atuais, quando der
    for (const id of curtidos) {
      if (!curtidosItens.some(i => i.id === id)) {
        const item = dados.itens.find(i => i.id === id);
        if (item) curtidosItens.push(item);
      }
    }
    gravar("fl-curtidos-itens", curtidosItens);
    desenhar();
    if (manual) toast(`Atualizado às ${new Date(dados.atualizado).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}`);
    gravar("fl-ultima-visita", new Date().toISOString());
  } catch {
    desenhar();
    $("#aviso").textContent = location.protocol === "file:"
      ? "O app não funciona abrindo o arquivo direto. Use o testar.bat ou publique no GitHub."
      : "Não consegui carregar as notícias. Confira a internet e toque em atualizar.";
    if (manual) toast("Não consegui atualizar.");
  } finally {
    btn.classList.remove("girando"); btn.disabled = false;
  }
}

$("#busca").addEventListener("input", e => { busca = e.target.value; limite = 15; desenhar(); });
addEventListener("scroll", () => { $("#topo").hidden = scrollY < 900; }, { passive: true });

document.addEventListener("click", async e => {
  const lerLink = e.target.closest("[data-ler]");
  if (lerLink && !lidos.includes(lerLink.dataset.ler)) {
    lidos = [...lidos, lerLink.dataset.ler].slice(-1000);
    gravar("fl-lidos", lidos);
    const art = lerLink.closest("article");
    if (art) art.classList.add("lido");
  }
  const b = e.target.closest("button");
  if (!b) return;
  const d = b.dataset;
  if (b.id === "titulo" || b.id === "topo") return scrollTo({ top: 0, behavior: "smooth" });
  if (b.id === "atualizar") return carregar(true); // mantém o limite já carregado
  if (b.id === "resumo-toggle") { resumoAberto = !resumoAberto; return desenhar(); }
  if (d.fecharNovidades !== undefined && b.hasAttribute("data-fechar-novidades")) { novidadesFechadas = true; return desenhar(); }
  if (b.hasAttribute("data-limpar-tudo")) { limparFiltros(); return desenhar(); }
  if (d.limpar) {
    if (d.limpar === "fonte") fonte = "";
    else if (d.limpar === "tema") tema = "todos";
    else if (d.limpar === "lang") lang = "todos";
    else if (d.limpar === "categoria") categoria = "";
    else if (d.limpar === "pais") pais = "";
    else if (d.limpar === "busca") { busca = ""; $("#busca").value = ""; }
    limite = 15; return desenhar();
  }
  if (d.grupo) { gruposAbertos.has(d.grupo) ? gruposAbertos.delete(d.grupo) : gruposAbertos.add(d.grupo); return desenhar(); }
  if (d.resumo) { resumosAbertos.has(d.resumo) ? resumosAbertos.delete(d.resumo) : resumosAbertos.add(d.resumo); return desenhar(); }
  if (d.verFonte) { fonte = d.verFonte; aba = "inicio"; limite = 15; scrollTo(0, 0); return desenhar(); }
  if (d.alternarFonte) {
    fontesOff = fontesOff.includes(d.alternarFonte)
      ? fontesOff.filter(n => n !== d.alternarFonte) : [...fontesOff, d.alternarFonte];
    gravar("fl-fontes-off", fontesOff);
    toast(fontesOff.includes(d.alternarFonte) ? `${d.alternarFonte} desligada` : `${d.alternarFonte} ligada`);
    return desenhar();
  }
  if (b.hasAttribute("data-ir-feed")) { aba = "inicio"; return desenhar(); }
  if (b.hasAttribute("data-limpar-aba")) {
    if (!confirm(aba === "salvos" ? "Apagar todas as notícias salvas?" : "Apagar todas as curtidas?")) return;
    if (aba === "salvos") { salvos = []; gravar("fl-salvos", salvos); }
    else { curtidos = []; curtidosItens = []; gravar("fl-curtidos", curtidos); gravar("fl-curtidos-itens", curtidosItens); }
    toast("Tudo limpo.");
    return desenhar();
  }
  if (b.id === "mais") limite += 15;
  else if (d.aba) { aba = d.aba; limite = 15; scrollTo(0, 0); }
  else if (d.tema) { tema = d.tema; limite = 15; }
  else if (d.lang) { lang = d.lang; limite = 15; }
  else if (d.categoria !== undefined) { categoria = d.categoria; limite = 15; }
  else if (d.pais !== undefined) { pais = d.pais; limite = 15; }
  else if (d.fonte) { fonte = fonte === d.fonte ? "" : d.fonte; limite = 15; }
  else if (d.acao) {
    const id = b.closest("article").dataset.id;
    const item = porId(id);
    if (!item) return;
    if (d.acao === "enviar") {
      try {
        const url = urlSegura(item.link);
        if (!url) { toast("Link inválido."); return; }
        if (navigator.share) await navigator.share({ title: item.titulo, url });
        else { await navigator.clipboard.writeText(url); toast("Link copiado"); }
      } catch (err) {
        if (err && err.name !== "AbortError") {
          try { await navigator.clipboard.writeText(urlSegura(item.link)); toast("Link copiado"); }
          catch { toast("Não consegui compartilhar."); }
        }
      }
      return;
    }
    if (d.acao === "curtir") {
      if (curtidos.includes(id)) {
        curtidos = curtidos.filter(x => x !== id);
        curtidosItens = curtidosItens.filter(i => i.id !== id);
      } else {
        curtidos = [...curtidos, id].slice(-500);
        curtidosItens = [item, ...curtidosItens].slice(0, 500);
        toast("Curtido");
      }
      gravar("fl-curtidos", curtidos); gravar("fl-curtidos-itens", curtidosItens);
    } else {
      if (salvos.some(s => s.id === id)) { salvos = salvos.filter(s => s.id !== id); toast("Removido dos Salvos"); }
      else { salvos = [item, ...salvos]; toast("Salvo em Salvos"); }
      gravar("fl-salvos", salvos);
    }
  } else return;
  desenhar();
});

carregar();
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
