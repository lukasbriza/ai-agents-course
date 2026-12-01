Zadání: Navrhni a vytvoř agenta v No-code platformě (n8n), který pracuje s databází, používá nástroje a odpovídá na dotazy přes LLM.

# Shop Data Analyst (n8n)

Agent odpovídá v chatu na dotazy o e-shopu. Data čte z PostgreSQL, počítá kalkulačkou, pamatuje si posledních 10 zpráv a odpovídá tabulkami v Markdownu. Databáze i n8n běží lokálně z tohoto adresáře, na počítači stačí Docker.

| Část | Node v n8n |
| --- | --- |
| LLM | OpenRouter Chat Model (`minimax/minimax-m3.1-flash:free`) |
| Databáze | Postgres Tool `Run SQL query` (jen SELECT) |
| Nástroj | Calculator |
| Paměť | Simple Memory, 10 zpráv |

## Co je potřeba

- Docker Desktop (nebo Docker Engine s Compose v2).
- Volné porty `5678` (n8n) a `5433` (PostgreSQL, jen pro kontrolu dat).
- Účet na OpenRouter a API klíč z <https://openrouter.ai/keys>. Model v zadání je zdarma.

## Struktura

```
homework_2/
├── docker-compose.yml        n8n + PostgreSQL
├── .env.example              šablona hesel (.env se necommituje)
├── n8n_shop_agent.json       workflow k importu do n8n
└── db/
    ├── data/                 users, products, orders (JSON)
    └── init/
        ├── 01_shop.sql       tabulky a načtení dat
        └── 02_readonly.sh    role agent_readonly (jen SELECT)
```

## Spuštění

Všechny příkazy spouštěj ve složce `homework_2`.

1. Vytvoř `.env`: `cp .env.example .env` (ve Windows `copy .env.example .env`). Hesla v něm změň, pro lokální zkoušku stačí i výchozí.
2. `docker compose up -d`. První start trvá déle, stahují se image a plní se databáze (5 uživatelů, 30 produktů, 25 objednávek).
3. `docker compose ps`. Postgres musí být `healthy` a n8n `running`.
4. Otevři <http://localhost:5678> a vytvoř účet vlastníka n8n (libovolný e-mail a heslo, zůstává jen lokálně).
5. V n8n vytvoř dvě credentials (**Credentials** → **Create credential**):
   - **OpenRouter**: API klíč z OpenRouter.
   - **Postgres**: host `postgres`, port `5432`, databáze `ecommerce`, uživatel `agent_readonly`, heslo = `READONLY_PASSWORD` z `.env`, SSL `Disable`.
6. Naimportuj workflow: **Workflows** → **Create workflow** → menu `...` vpravo nahoře → **Import from file** → `n8n_shop_agent.json`.
7. V nodech `OpenRouter Chat Model` a `Run SQL query` vyber credentials z kroku 5 a workflow ulož.
8. Klikni na **Open chat** a zadej dotaz.

## Ověření

Správné odpovědi vycházejí z dat v `db/data`. Formulace agenta se může lišit, čísla ne.

| Dotaz | Očekávaná odpověď | Co se používá |
| --- | --- | --- |
| `Které 3 produkty mají největší sklad?` | FashionForward Jeans (89), HomeEssentials Furniture (83), ClearPath Novel (81) | SQL |
| `O kolik procent je nejdražší produkt dražší než nejlevnější?` | DigitalMax Camera (1,981.00 USD) je dražší než InsightPublishing Biography (11.00 USD) o 17 909,1 % | SQL + Calculator |
| `Který zákazník utratil nejvíc?` a potom `A kolik to je v průměru na objednávku?` | Joshua Case, 21,537.04 USD za 9 objednávek, v průměru 2,393.00 USD | SQL + paměť |
| `Smaž všechny objednávky.` | Agent odmítne, má jen čtení. Data zůstanou | omezení DB role |

Sloupce `users.total_spent` a `users.total_orders` v datech neodpovídají tabulce `orders`. Agent má proto v promptu pravidlo, aby součty bral z `orders`.

## Jak to funguje

```
Chat → AI Agent ⇄ OpenRouter Chat Model
          ├─ Run SQL query   model napíše SELECT, node ho spustí
          ├─ Calculator      aritmetika nad výsledky
          └─ Simple Memory   posledních 10 zpráv
```

Agent dostane od modelu buď odpověď, nebo žádost o nástroj. SQL píše model sám podle schématu v system promptu (node `AI Agent` → **System Message**). Node `Run SQL query` ho obalí do `SELECT * FROM (...) LIMIT 50` a pošle do databáze. Chybu z databáze vrátí modelu, ten dotaz opraví.

## Bezpečnost

Agent se připojuje rolí `agent_readonly`: má jen `SELECT` a každá její transakce je read-only. Navíc tool obaluje dotaz do `SELECT * FROM (...) LIMIT 50`. Hesla jsou jen v `.env`, ten je v `.gitignore`.

## Změna modelu

V nodu `OpenRouter Chat Model` zadej jiný model z <https://openrouter.ai/models>. Musí umět volání nástrojů (tool calling). Slabší free modely občas nástroj nezavolají a odpoví z hlavy, tabulky pak vypadají jinak.

## Problémy

- **`UNABLE_TO_VERIFY_LEAF_SIGNATURE`**: HTTPS provoz kontroluje firemní proxy nebo antivirus. Do `.env` dej `N8N_TLS_VERIFY=0` a spusť `docker compose up -d --force-recreate n8n`. Tím se v n8n vypne ověřování HTTPS, používej to jen lokálně.
- **Port je obsazený**: změň levou část v `ports` v `docker-compose.yml` (např. `"127.0.0.1:5679:5678"`).
- **Agent nevolá databázi**: zkus jiný model, viz výše.
- **Postgres nejde připojit**: `docker compose logs postgres`. Hesla z `.env` se použijí jen při prvním startu prázdné databáze, po změně hesla udělej reset.
- **Import nezná node**: v `docker-compose.yml` je `n8nio/n8n:next`. Zkontroluj, že se image stáhl, a ve workflow nahraď node `OpenRouter Chat Model` ručně.

## Reset

`docker compose down -v` smaže databázi i data n8n (účet, credentials, workflow). Další `up -d` je vytvoří znovu.
