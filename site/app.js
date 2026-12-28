"use strict";
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const ler = (k, padrao) => { try { return JSON.parse(localStorage.getItem(k)) ?? padrao; } catch { return padrao; } };
const gravar = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };

let dados = { itens: [], fontes: [], atualizado: null };
let aba = "inicio", tema = "todos", lang = "todos", fonte = "", limite = 15;
let salvos = ler("fl-salvos", []), curtidos = ler("fl-curtidos", []);

const sigla = n => ({ "Agência Brasil": "AB", "BBC News Brasil": "BBC", "BBC World": "BBC", "DW Brasil": "DW",
  "DW English": "DW", "Câmara dos Deputados": "CD", "Senado Notícias": "SF", "The Guardian": "G",
  "NPR World": "NPR", "Al Jazeera": "AJ", "Folha de S.Paulo": "FSP", "Prensa Latina": "PL" }[n] || n.slice(0, 2).toUpperCase());

// iniciais por baixo, ícone oficial por cima (se não carregar, ficam as iniciais)
const avatar = (nome, url, tag = "span") => `<${tag} class="av">${esc(sigla(nome))}${
  url ? `<img src="${esc(url)}" alt="" referrerpolicy="no-referrer">` : ""}</${tag}>`;
const conferirImagens = () => document.querySelectorAll(".midia img, .av img").forEach(img => img.onerror = () => img.remove());

function quando(iso) {
  if (!iso) return "data não informada";
  const min = Math.max(0, Math.round((Date.now() - new Date(iso)) / 60000));
  if (min < 60) return `há ${min} min`;
  if (min < 1440) return `há ${Math.floor(min / 60)} h`;
  return `há ${Math.floor(min / 1440)} d`;
}

const outras = i => (i.relacionadas || []).map(id => dados.itens.find(x => x.id === id)).filter(Boolean);

function comparar(item) {
  const caixa = document.createElement("div");
  caixa.className = "painel";
  caixa.innerHTML = `<section><button class="fechar" aria-label="Fechar">×</button><h3>Mesmo assunto em outras fontes</h3>
    <small>A combinação é automática, pelos títulos: confira se é o mesmo fato.</small>${[item, ...outras(item)].map(i => `
    <a href="${esc(i.link)}" target="_blank" rel="noopener noreferrer" style="--c:${esc(i.cor)}">${avatar(i.fonte, i.icone)}
      <span><small>${esc(i.fonte)} · ${esc(i.tipo)}</small><b lang="${esc(i.lang)}">${esc(i.titulo)}</b>
      ${i.aviso ? `<em>⚠ ${esc(i.aviso)}</em>` : ""}</span></a>`).join("")}</section>`;
  caixa.onclick = e => { if (e.target === caixa || e.target.closest(".fechar")) caixa.remove(); };
  document.body.append(caixa);
  conferirImagens();
}

function post(i) {
  const salvo = salvos.some(s => s.id === i.id), curtido = curtidos.includes(i.id);
  return `<article data-id="${esc(i.id)}" style="--c:${esc(i.cor)}">
    <div class="topo">${avatar(i.fonte, i.icone)}<div><b>${esc(i.fonte)}</b>
      <small>${esc(i.tipo)} · ${i.lang === "pt" ? "PT" : "EN"} · ${i.tema === "brasil" ? "Brasil" : "Mundo"}</small></div></div>
    ${i.aviso ? `<p class="alerta">⚠ ${esc(i.aviso)}</p>` : ""}
    <div class="midia">${i.imagem ? `<img src="${esc(i.imagem)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : ""}
      <h2 lang="${esc(i.lang)}">${esc(i.titulo)}</h2></div>
    <div class="acoes">
      <button data-acao="curtir" class="${curtido ? "on" : ""}" aria-label="Curtir">${curtido ? "♥" : "♡"}</button>
      <button data-acao="enviar" aria-label="Compartilhar">➤</button>
      <button data-acao="salvar" class="${salvo ? "on" : ""}" aria-label="Salvar">${salvo ? "★" : "☆"}</button>
      <a href="${esc(i.link)}" target="_blank" rel="noopener noreferrer">Ler na fonte ↗</a></div>
    ${i.resumo ? `<p class="legenda" lang="${esc(i.lang)}">${esc(i.resumo)}</p>` : ""}
    ${outras(i).length ? `<button class="outras" data-outras="${esc(i.id)}">Ver em outras fontes (${outras(i).length}) ›</button>` : ""}
    <time>${quando(i.data)}</time></article>`;
}

function desenhar() {
  document.querySelectorAll("nav button").forEach(b => b.classList.toggle("on", b.dataset.aba === aba));
  const inicio = aba === "inicio";
  $("#stories").hidden = $("#filtros").hidden = !inicio;

  const nomes = [...new Map(dados.itens.map(i => [i.fonte, i]))];
  $("#stories").innerHTML = nomes.map(([n, i]) =>
    `<button data-fonte="${esc(n)}" class="${fonte === n ? "on" : ""}" style="--c:${esc(i.cor)}">${avatar(n, i.icone, "i")}<span>${esc(n)}</span></button>`).join("");
  const chip = (grupo, v, txt, atual) => `<button data-${grupo}="${v}" class="${atual === v ? "on" : ""}">${txt}</button>`;
  $("#filtros").innerHTML = chip("tema","todos","Tudo",tema) + chip("tema","brasil","Brasil",tema) + chip("tema","mundo","Mundo",tema)
    + chip("lang","todos","PT + EN",lang) + chip("lang","pt","Português",lang) + chip("lang","en","English",lang);

  if (aba === "fontes") {
    $("#mais").hidden = true;
    $("#aviso").textContent = "Nenhuma fonte é neutra. A lista é uma escolha editorial: compare em temas polêmicos.";
    $("#feed").innerHTML = dados.fontes.map(f => `<div class="fonte" style="--c:${esc(f.cor || "#444")}">${avatar(f.nome, f.icone)}<div><b>${esc(f.nome)}</b>
      <small>${esc(f.tipo)} · ${f.lang.toUpperCase()} · ${f.erro ? "fora do ar na última coleta" : f.quantidade + " notícias"}</small></div></div>`).join("");
    conferirImagens();
    return;
  }
  const lista = inicio ? dados.itens.filter(i => (tema === "todos" || i.tema === tema)
    && (lang === "todos" || i.lang === lang) && (!fonte || i.fonte === fonte)) : salvos;
  $("#feed").innerHTML = lista.slice(0, limite).map(post).join("");
  // sem foto (ou foto bloqueada): fica o fundo colorido com o título
  conferirImagens();
  $("#mais").hidden = lista.length <= limite;
  const velho = dados.atualizado && Date.now() - new Date(dados.atualizado) > 6 * 3600e3;
  $("#aviso").textContent = !lista.length ? (inicio ? "Nada neste filtro agora." : "Toque em ☆ para salvar uma notícia.")
    : inicio && velho ? `Atenção: última coleta ${quando(dados.atualizado)}.` : "";
}

async function carregar() {
  $("#aviso").textContent = "Carregando…";
  try {
    const r = await fetch("noticias.json", { cache: "no-store" });
    if (!r.ok) throw new Error();
    dados = await r.json();
    desenhar();
  } catch {
    desenhar();
    $("#aviso").textContent = location.protocol === "file:"
      ? "O app não funciona abrindo o arquivo direto. Use o testar.bat ou publique no GitHub."
      : "Não consegui carregar as notícias. Confira a internet e toque em ↻.";
  }
}

document.addEventListener("click", async e => {
  const b = e.target.closest("button, .legenda");
  if (!b) return;
  if (b.classList.contains("legenda")) return void b.classList.toggle("aberta");
  const d = b.dataset;
  if (d.outras) return comparar([...dados.itens, ...salvos].find(i => i.id === d.outras));
  if (b.id === "atualizar") { limite = 15; return carregar(); }
  if (b.id === "mais") limite += 15;
  else if (d.aba) { aba = d.aba; limite = 15; scrollTo(0, 0); }
  else if (d.tema) { tema = d.tema; limite = 15; }
  else if (d.lang) { lang = d.lang; limite = 15; }
  else if (d.fonte) { fonte = fonte === d.fonte ? "" : d.fonte; limite = 15; }
  else if (d.acao) {
    const id = b.closest("article").dataset.id;
    const item = [...dados.itens, ...salvos].find(i => i.id === id);
    if (d.acao === "enviar") {
      try {
        if (navigator.share) await navigator.share({ title: item.titulo, url: item.link });
        else { await navigator.clipboard.writeText(item.link); $("#aviso").textContent = "Link copiado."; }
      } catch {}
      return;
    }
    if (d.acao === "curtir") {
      curtidos = curtidos.includes(id) ? curtidos.filter(x => x !== id) : [...curtidos, id].slice(-500);
      gravar("fl-curtidos", curtidos);
    } else {
      salvos = salvos.some(s => s.id === id) ? salvos.filter(s => s.id !== id) : [item, ...salvos];
      gravar("fl-salvos", salvos);
    }
  } else return;
  desenhar();
});

carregar();
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
