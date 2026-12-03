import asyncio
import logging
import sys
import os

from engine.config import API_BASE, EPICS, CYCLE_S, DRY_RUN
from engine.broker.capital_client import CapitalClient
from engine.strategies.swing import run_swing_cycle
from engine.strategies.scalper import run_scalper_cycle

# Setup Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
log = logging.getLogger("engine_main")

async def swing_task(client):
    """Runs the Swing strategy every 5 minutes."""
    while True:
        try:
            await asyncio.to_thread(run_swing_cycle, client)
        except Exception as e:
            log.error(f"Swing Task Error: {e}")
        
        log.info(f"⏳ [SWING] Sleeping for {CYCLE_S} seconds...")
        await asyncio.sleep(CYCLE_S)

async def scalper_task(client):
    """Runs the Scalper strategy every 30 seconds."""
    SCALPER_SLEEP = 30
    while True:
        try:
            await asyncio.to_thread(run_scalper_cycle, client)
        except Exception as e:
            log.error(f"Scalper Task Error: {e}")
            
        await asyncio.sleep(SCALPER_SLEEP)

async def main():
    log.info("🚀 Starting FlexLivingstone Multi-Strategy Engine...")
    
    api_key  = os.getenv("CAP_API_KEY")
    email    = os.getenv("CAP_EMAIL")
    password = os.getenv("CAP_PASSWORD")
    
    if not all([api_key, email, password]):
        log.error("❌ Missing Capital.com credentials.")
        sys.exit(1)

    client = CapitalClient(API_BASE, api_key, email, password)
    
    try:
        client.login()
    except Exception as e:
        log.error(f"❌ Could not log in: {e}")
        sys.exit(1)

    log.info(f"Engine running. Swing Epics: {EPICS} | Dry Run: {DRY_RUN}")

    # Start BOTH strategies concurrently
    task1 = asyncio.create_task(swing_task(client))
    task2 = asyncio.create_task(scalper_task(client))
    
    # Keep the engine running forever
    await asyncio.gather(task1, task2)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Engine stopped by user.")
