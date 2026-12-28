# FRONTLINE — como colocar no celular

É um app web instalável. O GitHub coleta as notícias a cada ~30 minutos e hospeda o app de graça.
Faça os passos no computador (é bem mais fácil que no celular).

1. Crie uma conta em github.com.
2. Crie um repositório **público** chamado `frontline` (botão "New").
3. No repositório: **Settings > Pages > Source: GitHub Actions**.
4. **Add file > Upload files**: arraste `coletar.py`, `LEIA-ME.md` e a pasta `site`. Clique em **Commit changes**.
5. A pasta `.github` costuma ficar escondida, então crie o arquivo à mão: **Add file > Create new file**,
   nome `.github/workflows/atualizar.yml`, cole o conteúdo do arquivo de mesmo nome (também está em
   `atualizar.yml.txt`) e faça o commit.
6. Abra a aba **Actions** e espere o "Atualizar e publicar" ficar verde (1 a 2 minutos).
   Se não começar sozinho: clique nele > **Run workflow**.
7. O endereço será `https://SEU-USUARIO.github.io/frontline/`.
8. No celular: Android (Chrome) > menu ⋮ > **Adicionar à tela inicial / Instalar app**.
   iPhone (Safari) > Compartilhar > **Adicionar à Tela de Início**.

## Bom saber
- A aba **Fontes** mostra a saúde de cada fonte na última coleta (ok, sem notícias recentes ou
  fora do ar, com o erro resumido e o horário da última coleta boa). Se alguma ficar "fora do ar"
  por vários dias, o endereço do feed pode ter mudado: veja o log da aba Actions e ajuste a
  lista `FONTES` em `coletar.py`.
- Se uma coleta render poucas fontes/matérias, ela é descartada e a versão anterior continua
  no ar (o job do Actions fica vermelho para avisar). Nunca publica um feed vazio por cima do bom.
- O app avisa quando os dados têm mais de 2 horas ("podem estar desatualizados").
- O agendamento do GitHub pode atrasar, e é desativado após 60 dias sem mudanças no repositório
  (basta reativar na aba Actions).
- O app mostra só título, trecho e foto do feed, com link para a matéria original. Para uso pessoal.
- Curtidas e salvos ficam apenas no seu aparelho.
- O filtro Brasil/Mundo nas fontes gerais usa palavras-chave e pode errar às vezes.

## Testar no computador (opcional)
    python coletar.py
    python -m http.server -d site 8000

Testes automatizados do coletor (sem rede, só biblioteca padrão; também rodam no CI a cada push/PR):
    python -m unittest discover -s tests -v

## O que o app faz
- Feed de notícias do Brasil e do mundo, só de fontes públicas, oficiais e imprensa confiável — sem
  algoritmo. São 27 fontes (a lista completa, com a natureza de cada uma, fica na aba **Fontes**,
  onde também dá para ligar/desligar fontes e tocar numa para ver só ela).
- Busca por palavra-chave, filtros por região (Brasil/Mundo), país/região (uma matéria pode ser
  de vários países ao mesmo tempo), idioma e categoria, e chips dos filtros ativos que podem
  ser removidos um a um.
- Quando várias fontes cobrem o mesmo fato, o cartão mostra "N fontes sobre este fato" e expande
  para comparar as manchetes lado a lado (a combinação é automática, pelos títulos).
- **Resumo do dia** (top 5 Brasil + top 5 mundo), aviso de notícias novas desde a última visita,
  abas **Salvos** e **Curtidos**, e matérias já lidas aparecem esmaecidas.
- No computador, o layout usa barra lateral e 2–3 colunas; no celular, uma coluna.
