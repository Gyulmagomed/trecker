import aiosqlite
import asyncio
from datetime import datetime

class Database:
    def __init__(self, db_path='portfolio.db'):
        self.db_path = db_path

    async def create_tables(self):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    api_key TEXT,
                    api_secret TEXT,
                    exchange TEXT DEFAULT 'binance',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            await db.execute('''
                CREATE TABLE IF NOT EXISTS portfolio_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    total_balance REAL,
                    pnl REAL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')
            
            await db.commit()

    async def add_user(self, user_id: int, api_key: str, api_secret: str, exchange: str = 'binance'):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'INSERT OR REPLACE INTO users (user_id, api_key, api_secret, exchange) VALUES (?, ?, ?, ?)',
                (user_id, api_key, api_secret, exchange)
            )
            await db.commit()

    async def get_user(self, user_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                'SELECT api_key, api_secret, exchange FROM users WHERE user_id = ?', 
                (user_id,)
            ) as cursor:
                result = await cursor.fetchone()
                return result

    async def delete_user(self, user_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('DELETE FROM users WHERE user_id = ?', (user_id,))
            await db.execute('DELETE FROM portfolio_history WHERE user_id = ?', (user_id,))
            await db.commit()

    async def save_portfolio_snapshot(self, user_id: int, total_balance: float, pnl: float):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                'INSERT INTO portfolio_history (user_id, total_balance, pnl) VALUES (?, ?, ?)',
                (user_id, total_balance, pnl)
            )
            await db.commit()

    async def get_portfolio_history(self, user_id: int, limit: int = 10):
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                'SELECT total_balance, pnl, timestamp FROM portfolio_history WHERE user_id = ? ORDER BY timestamp DESC LIMIT ?',
                (user_id, limit)
            ) as cursor:
                return await cursor.fetchall()