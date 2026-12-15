# Long Tail 提交包（待 liu 批准公开后执行）

截止：2026-12-16 07:59 CST（Superteam Earn）。Dark Factory 2026-12-15 01:00 CST 开赛，
所以批准窗口是 12-14 晚上：先交 Long Tail，再进 Dark Factory，不撞车。

## 已核实（2026-12-14 上午复核）
- 44 个离线测试全过（python3 -m unittest discover -s tests，约 1 秒；2026-12-15 04:33 CST 复跑 Ran 44 tests OK）。
- demo 夹具模式可跑：bonk 72.2/100 RELATIVELY HEALTHY，与 DEMO_SCRIPT.md 台词一致。
- 密钥扫描：仓库内无真实 API key、无邮箱/电话/真名；只有测试用的 test-key 占位。
  CoinGecko key 只走 COINGECKO_API_KEY 环境变量，不进仓库、不进录屏。
- 未核实：CoinGecko Analyst key 实时调用（12-13 被审批门拦下，未发出请求）；
  录屏用夹具模式，不依赖实时调用，提交不受影响。

## 批准后执行顺序（Muse 全包，liu 只点一次批准）
1. 建公开 GitHub 仓（gggghf），推代码 + README + DEMO_SCRIPT.md。
2. 按 DEMO_SCRIPT.md 录 ≤3 分钟屏幕演示（夹具模式，无出镜、无 key 画面），公开上传。
3. Superteam Earn 提交：填下方文案 + 仓库链接 + 视频链接，回读确认后汇报。

## 提交文案草稿
Title: Long Tail Token Due-Diligence Agent — CoinGecko × Solana risk screening

Description:
Long-tail Solana tokens are where due diligence matters most and data is
thinnest. This agent takes a CoinGecko coin id, pulls market data from the
CoinGecko API (price, market cap, FDV, volume, ATH drawdown, community/dev
scores), resolves the token's Solana mint from CoinGecko platform data, and
cross-checks on-chain supply and mint-authority status via Solana public RPC.
It then scores the token across six transparent dimensions — liquidity,
valuation sanity, momentum stability, drawdown, on-chain hygiene, and
community/dev signals — with explicit weights and every number cited to its
source. Output is a Markdown report or JSON for other agents. 44 offline
tests cover scoring boundaries, malformed API payloads, and both API clients.
Heuristic screening over public data, not financial advice.

Data/Solana usage: CoinGecko API v3 is the core data source; Solana mainnet
public RPC (getTokenSupply, getAccountInfo) verifies supply and mint
authority on-chain.
