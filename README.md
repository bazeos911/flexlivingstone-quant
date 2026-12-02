# 🧠 FlexLivingstone Quant

> A multi-asset, 5-layer defense algorithmic trading engine with a secure FastAPI dashboard.

**FlexLivingstone Quant** is a production-grade automated trading system designed for Capital.com. It is built with a strict emphasis on risk management, modular microservice architecture, and failsafe execution.

## 🛡️ The 5-Layer Defense System

No trade is executed unless all 5 layers return a `TRUE` signal.

1. **Math Layer (ADX & RSI):** Filters out choppy markets. Only trades when a trend is confirmed.
2. **News Layer (NewsAPI & CryptoPanic):** Fetches real-time sentiment data.
3. **AI Layer (Local LLM / DeepSeek):** Analyzes the news for market sentiment (BUY/SELL/HOLD).
4. **Macro Confirmation (Yahoo Finance):** Uses a 20-SMA to verify the macro trend aligns with the signal.
5. **Execution Defense (Capital.com):** Ensures no duplicate trades are opened on a single asset.

## 🏗️ Architecture

```mermaid
graph TD
    A[Trading Bot Loop] --> B(Capital.com Broker)
    B --> C{Math Layer: RSI/ADX}
    C -->|Veto| A
    C -->|Pass| D(News API)
    D --> E(AI Sentiment Analysis)
    E --> F{Yahoo Finance Trend}
    F -->|Veto| A
    F -->|Confirm| G[Execute Trade]
    G --> H[(Dashboard Database)]
