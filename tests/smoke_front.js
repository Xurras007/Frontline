"use strict";
// Smoke test do front (v0.4) sem dependências: roda site/app.js num DOM
// mínimo simulado e confere leitura em 3 camadas, selos, dossiê, notícia
// sem contexto e neutralização de XSS. Uso: node tests/smoke_front.js
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const assert = require("assert");

const raiz = path.join(__dirname, "..");
const dossiesJson = JSON.parse(fs.readFileSync(path.join(raiz, "site/dossies.json"), "utf8"));

const itemCuba = { id: "abc1", titulo: "Governo condena ataque dos EUA a Cuba",
  resumo: "Nota oficial sobre Havana.", link: "https://exemplo.com/cuba",
  imagem: "https://exemplo.com/foto.jpg", aviso: "", data: new Date().toISOString(),
  fonte: "BBC News Brasil", tipo: "imprensa pública britânica", cor: "#b80000",
  lang: "pt", tema: "mundo", paises: ["CU", "US"], categoria: "Geopolítica",
  icone: "", relacionadas: ["abc2"] };
const itemCobertura = { ...itemCuba, id: "abc2", fonte: "Reuters",
  titulo: "Brasil condena ataque a Cuba nos mais veementes termos", relacionadas: ["abc1"] };
const itemSemContexto = { id: "xyz9", titulo: "Time vence jogo por 2 a 0",
  resumo: "Partida equilibrada.", link: "https://exemplo.com/jogo", imagem: "",
  aviso: "", data: new Date().toISOString(), fonte: "g1", tipo: "portal privado",
  cor: "#c00", lang: "pt", tema: "brasil", paises: ["BR"], categoria: "Esporte",
  icone: "", relacionadas: [] };
const itemXss = { ...itemSemContexto, id: "xss1",
  titulo: '<script>alert(1)</script><img src=x onerror=alert(2)>',
  resumo: '"><svg onload=alert(3)>', link: "javascript:alert(4)",
  imagem: "javascript:alert(5)", fonte: "<b>Fonte</b>" };

const noticias = { schema_version: 2, generated_at: new Date().toISOString(),
  atualizado: new Date().toISOString(), fontes: [],
  itens: [itemCuba, itemCobertura, itemSemContexto, itemXss] };

// DOM mínimo: elementos falsos por seletor, com o que o app.js usa.
function elemento() {
  return { innerHTML: "", textContent: "", hidden: false, value: "", dataset: {},
    style: {}, disabled: false,
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    addEventListener() {}, setAttribute() {}, focus() {},
    querySelectorAll: () => [], closest: () => null };
}
const elementos = new Map();
const document = {
  querySelector: s => { if (!elementos.has(s)) elementos.set(s, elemento()); return elementos.get(s); },
  querySelectorAll: () => [],
  addEventListener() {},
};
const memoria = new Map();
const contexto = {
  document, console, URL, Date, JSON, Math, Set, Map, Promise, RegExp, String,
  setTimeout, clearTimeout,
  localStorage: { getItem: k => memoria.get(k) ?? null,
                  setItem: (k, v) => memoria.set(k, v) },
  location: { hash: "", pathname: "/Frontline/", search: "",
              origin: "https://exemplo.github.io", protocol: "https:" },
  history: { length: 1, back() {}, replaceState() {} },
  navigator: {},
  addEventListener() {}, scrollTo() {}, scrollY: 0,
  fetch: async url => ({ ok: true, json: async () =>
    url.includes("dossies") ? dossiesJson : noticias }),
};
contexto.window = contexto;
vm.createContext(contexto);

const fonte = fs.readFileSync(path.join(raiz, "site/app.js"), "utf8")
  + "\n;globalThis.__t = { post, leituraHtml, dossieHtml, dossieDaNoticia, seloHtml,"
  + " fonteHtml, fontesHtml,"
  + " desenhar, setVista: v => { vista = v; }, setAba: a => { aba = a; } };";
vm.runInContext(fonte, contexto);

(async () => {
  await new Promise(r => setTimeout(r, 50));  // deixa o carregar() terminar
  const t = contexto.__t;
  const feed = () => elementos.get("#feed").innerHTML;

  // associação notícia <-> dossiê: termo central + contexto da crise
  assert.strictEqual(t.dossieDaNoticia(itemCuba).slug, "eua-cuba");
  assert.strictEqual(t.dossieDaNoticia(itemSemContexto), null);
  // "Cuba" genérico, sem contexto da crise, NÃO liga ao dossiê do ataque
  const itemCubaGenerico = { ...itemCuba, id: "gen1",
    titulo: "Cuba inaugura centro social em Holguín",
    resumo: "Autoridades locais participaram da cerimônia de abertura." };
  assert.strictEqual(t.dossieDaNoticia(itemCubaGenerico), null,
    "notícia genérica sobre Cuba não pode ligar ao dossiê");
  assert.ok(!t.post(itemCubaGenerico, []).includes("Parte do dossiê"));

  // fontes dos dossiês: texto + link externo seguro, conferível
  for (const d of dossiesJson.dossies) {
    const html = t.fontesHtml(d.fontes);
    assert.ok(html.includes('target="_blank" rel="noopener noreferrer"'), d.slug);
    assert.ok(/href="https?:\/\//.test(html), `${d.slug}: fonte sem link`);
  }
  assert.ok(t.fonteHtml({ texto: "X", url: "javascript:alert(1)" }).includes("X"));
  assert.ok(!t.fonteHtml({ texto: "X", url: "javascript:alert(1)" }).includes("href"),
    "url javascript: não pode virar link de fonte");
  assert.strictEqual(t.fonteHtml("texto puro <b>"), "texto puro &lt;b&gt;");

  // cartão: abre leitura interna, mantém link da fonte, mostra chip do dossiê
  const cartao = t.post(itemCuba, [itemCobertura]);
  assert.ok(cartao.includes('data-abrir="abc1"'), "cartão abre a leitura");
  assert.ok(cartao.includes("Ler aqui") && cartao.includes("Fonte ↗"));
  assert.ok(cartao.includes("Parte do dossiê"), "chip do dossiê no cartão");

  // leitura em 3 camadas com selo revisado (EUA-Cuba foi aprovado)
  const leitura = t.leituraHtml(itemCuba);
  for (const trecho of ["1 · A notícia", "2 · O contexto FRONTLINE", "3 · A cobertura",
                        "Trecho fornecido pela fonte", "não republica o texto integral",
                        "Ler a matéria completa em BBC News Brasil",
                        "Por que importa", "O que se sabe", "O que não se sabe",
                        "revisado por humano", "Parte do dossiê",
                        "Como outros veículos cobriram", "Reuters"])
    assert.ok(leitura.includes(trecho), `leitura deveria conter: ${trecho}`);

  // notícia sem contexto: camada 2 honesta, sem quebrar
  const leituraSem = t.leituraHtml(itemSemContexto);
  assert.ok(leituraSem.includes("Ainda não há contexto"));
  assert.ok(leituraSem.includes("Nenhum outro veículo"));

  // selos: revisado verde, em-revisão âmbar, nunca 100% IA em dossiê
  assert.ok(t.seloHtml("revisado").includes("selo-revisado"));
  assert.ok(t.seloHtml("em-revisao").includes("aguardando revisão humana"));
  // os 3 pilotos foram revisados pelo Daniel (28/12/2026): selo verde
  for (const d of dossiesJson.dossies) {
    assert.strictEqual(d.selo, "revisado", d.slug);
    assert.ok(t.dossieHtml(d).includes("selo-revisado"), d.slug);
  }

  // página do dossiê completa (EUA-Cuba atualizado em 28/12 à tarde)
  const pagina = t.dossieHtml(dossiesJson.dossies[0]);
  for (const trecho of ["DOSSIÊ", "Resumo executivo", "Como chegamos aqui",
                        "Atores e interesses", "Cenários possíveis", "Glossário rápido",
                        "Fontes consultadas", "No feed agora",
                        "Wall Street Journal", "Guterres", "Conselho de Segurança",
                        'href="https://www.bbc.com/portuguese/articles/cqx22m7ne741o"'])
    assert.ok(pagina.includes(trecho), `dossiê deveria conter: ${trecho}`);
  // fontes do contexto na leitura também são links
  assert.ok(leitura.includes("Fontes do contexto:"));
  assert.ok(/Fontes do contexto: <a href="https:\/\//.test(leitura),
    "fontes do contexto deveriam ser clicáveis na leitura");

  // aba Dossiês lista os 3 pilotos
  t.setVista(null); t.setAba("dossies"); t.desenhar();
  for (const titulo of ["EUA × Cuba", "Rússia × Ucrânia", "China × Taiwan"])
    assert.ok(feed().includes(titulo), `aba Dossiês deveria listar ${titulo}`);

  // vista de leitura desenhada no feed
  t.setVista({ tipo: "leitura", id: "abc1" }); t.desenhar();
  assert.ok(feed().includes("Por que importa"));

  // XSS neutralizado no cartão e na leitura
  for (const html of [t.post(itemXss, []), t.leituraHtml(itemXss)]) {
    assert.ok(!html.includes("<script>alert"), "script não pode passar");
    assert.ok(!html.includes("onerror=alert(2)>"), "onerror não pode passar");
    assert.ok(!html.includes('href="javascript:'), "javascript: não pode virar link");
    assert.ok(html.includes("&lt;script&gt;"), "título deve vir escapado");
  }

  console.log("smoke_front: todos os checks passaram");
})().catch(e => { console.error("smoke_front FALHOU:", e.message); process.exit(1); });
