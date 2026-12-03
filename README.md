# 言行チェッカー（本音版）

就活の本音（稼ぎたい、安定したい、転勤したくない…）で、会社の約束（理念・MVV）が本当かを一次情報で照合するサイトです。

- 企業名を入れると、中継サーバーが **gBizINFO（職場情報・財務）**、**EDINET（有価証券報告書）**、**会社の公式サイト（理念・採用情報）** から一次情報を自動で集めます
- 本音ごとに「会社の約束｜事実｜判｜信頼度」の照合票を作ります
- 面接で聞きにくいことの失礼でない聞き方と、MVVに沿った「うその無い志望動機の軸」を出します

```
docs/     サイト本体（GitHub Pages で公開する）
worker/   中継サーバー（Cloudflare Workers）
test/     動作テスト（外部APIを偽物に差し替えて確かめる）
```

`docs/config.js` が空のままでも、アコムの例だけを使った**デモ表示**で動きます。まずGitHub Pagesに上げて画面を確かめてから、中継サーバーを用意してもかまいません。

---

## セットアップ手順

所要時間の目安：申請の返事待ちを除いて1〜2時間。

### 1. 必要なもの

| もの | 料金 | 用途 |
|---|---|---|
| GitHub アカウント | 無料 | サイトの公開（GitHub Pages） |
| Cloudflare アカウント | 無料（利用者が増えたら月5ドルのプラン） | 中継サーバー |
| gBizINFO の API トークン | 無料 | 職場情報・財務・公式サイトのURL |
| EDINET の API キー | 無料 | 有価証券報告書 |
| Anthropic の API キー | 有料（使った分だけ） | 照合・理念の抜き出し |
| パソコンの Node.js（20以上） | 無料 | 中継サーバーを Cloudflare に送る |

### 2. APIの利用申請（自分で行う）

1. **gBizINFO**：gBizINFO のサイト（https://info.gbiz.go.jp/）の「APIの利用」から利用申請します。申請が終わると、メールに書かれたURLで API トークンが表示されます。
2. **EDINET**：EDINET のサイトの API の案内ページから利用登録をして、API キー（Subscription-Key）を受け取ります。
3. **Anthropic**：Anthropic のコンソール（https://console.anthropic.com/）で API キーを作ります。**使いすぎを防ぐため、コンソールで月の利用上限を必ず設定してください。**

キーやトークンは他の人に見せたり、GitHub に上げたりしないでください。

### 3. 中継サーバーの準備

```bash
cd worker
npm install
npx wrangler login              # ブラウザが開くので Cloudflare にログイン
```

### 4. キャッシュ用の保存場所（KV）を作る

```bash
npx wrangler kv namespace create CACHE
```

表示された `id = "…"` を、`worker/wrangler.toml` の `ここにKVのIDを貼る` と置き換えます。

### 5. キーを登録する（画面に表示されず、Cloudflare の中にだけ保存されます）

```bash
npx wrangler secret put GBIZ_TOKEN          # gBizINFO のトークンを貼る
npx wrangler secret put EDINET_KEY          # EDINET のキーを貼る
npx wrangler secret put ANTHROPIC_API_KEY   # Anthropic のキーを貼る
npx wrangler secret put ADMIN_TOKEN         # 自分で決めた長い合言葉（管理用）
```

### 6. 中継サーバーを公開する

```bash
npx wrangler deploy
```

最後に `https://genkou-checker-api.<あなたの名前>.workers.dev` のようなURLが出ます。ブラウザで `そのURL/api/health` を開き、`"gbiz":true,"edinet":true,"ai":true` と出れば成功です。

### 7. 有価証券報告書の目録を作る

EDINET は「どの会社の有価証券報告書がどれか」を日付ごとにしか教えてくれないため、中継サーバーが1時間ごとに目録を少しずつ作ります（約1日で過去14か月分がそろいます）。急ぐときは次のコマンドを何回か実行すると早く進みます。

```bash
curl -X POST "https://<中継サーバーのURL>/api/admin/edinet?days=20" -H "authorization: Bearer <ADMIN_TOKEN>"
```

目録ができるまでの間、上場企業でも有価証券報告書が「集められなかった情報」に出ます。

### 8. サイトを GitHub Pages で公開する

1. GitHub で新しいリポジトリを作り、このフォルダの中身をすべて上げます（`node_modules` と `.dev.vars` は上げない。`.gitignore` で除外済み）。
2. `docs/config.js` の `window.GENKOU_API = '';` に、6 のURLを入れます。
   例：`window.GENKOU_API = 'https://genkou-checker-api.xxxx.workers.dev';`
3. リポジトリの Settings → Pages で、Branch を `main`、フォルダを `/docs` にして保存します。
4. 数分後に `https://<GitHubのユーザー名>.github.io/<リポジトリ名>/` で開けます。

### 9. 中継サーバーを自分のサイト専用にする

`worker/wrangler.toml` の `ALLOWED_ORIGINS = "*"` を、サイトのURLの先頭部分に変えて、もう一度 `npx wrangler deploy` します。

```toml
ALLOWED_ORIGINS = "https://kitkatsuzo.github.io"
```

---

## 使いすぎ防止

`worker/wrangler.toml` の数字で調整できます。

| 設定 | 初期値 | 意味 |
|---|---|---|
| `AI_PER_IP` | 30 | 1人（1つのIPアドレス）が1日に照合できる回数 |
| `AI_DAILY_CAP` | 500 | サイト全体で1日に照合できる回数 |
| `COMPANY_PER_IP` | 40 | 1人が1日に一次情報を集められる会社の数 |
| `SEARCH_PER_IP` | 200 | 1人が1日に検索できる回数 |

- 一次情報は7日間キャッシュするので、同じ会社を何人が見ても、集めに行くのは週1回です。
- Cloudflare の無料プランは、KV への書き込みが1日1,000回までです。1日数十人程度までなら無料で足ります。それより増えたら月5ドルの Workers Paid プランにしてください。
- Anthropic の料金は、コンソールで設定した上限を超えません。

## 仕組みと、信頼性のための工夫

- **理念（MVV）は原文と一字一句一致したものだけ使う**：AIが公式サイトから抜き出した文が、実際のページにそのまま書かれているかをプログラムで確かめ、無いものは捨てます（AIの作り話を防ぐため）。採用・制度の情報も同じです。
- **robots.txt を守る**：公式サイトが自動取得を禁止しているページは読みに行きません。そのため理念が「集められなかった情報」に出る会社もあります。
- **出典の信頼度**：gBizINFO（厚生労働省の職場情報など）と有価証券報告書は ◎高、公式サイトの採用情報と統合報告書は ○中として、AIに優先順位を伝えています。
- **本音はサーバーに保存しない**：本音・メモ・面接の答えは利用者のブラウザにだけ保存されます。照合のときにだけ中継サーバーを通ってAIに送られます。
- **出典の表示**：gBizINFO の職場情報には厚生労働省「職場情報総合サイト（しょくばらぼ）」等のデータが含まれます。サイトの下部に出典を表示しています。

## テスト

```bash
cd worker && npm install && cd ..
node test/worker.test.mjs
```

gBizINFO・EDINET・公式サイト・Claude をすべて偽物に差し替えて、検索、目録づくり、一次情報の収集（原文一致チェック、robots.txt、外部サイトに行かないこと）、照合、面接の答えでの見直し、入力チェック、回数制限を確かめます。

## わかっている限界

- gBizINFO の職場情報は、企業が厚生労働省のサイトに登録している場合だけ出ます。
- 有価証券報告書は上場企業など提出義務のある会社だけです。
- 公式サイトの作りによっては、理念や採用情報が見つからないことがあります。
- gBizINFO の職場情報の項目名は公開資料から推測している部分があります。初回は `/api/company?jcn=<法人番号>` を開いて、職場情報の出典に日本語の項目名が並んでいるか確かめてください（英語の項目名のまま出る項目は `worker/src/index.js` の `LABELS` に追加できます）。
- 判定はAIによるもので、間違えることがあります。大事な判断は出典を開いて確かめてください。
