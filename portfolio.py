import requests
import hmac
import hashlib
import time
import json
from typing import Dict, List, Tuple, Optional
from urllib.parse import urlencode
import uuid

class BinanceAPI:
    def __init__(self, api_key: str, api_secret: str):
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = 'https://api.binance.com'

    def _generate_signature(self, data: dict) -> str:
        query_string = urlencode(data)
        return hmac.new(
            self.api_secret.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

    async def test_connection(self) -> bool:
        """Проверяет валидность API ключей"""
        try:
            timestamp = int(time.time() * 1000)
            data = {'timestamp': timestamp}
            
            signature = self._generate_signature(data)
            data['signature'] = signature
            
            headers = {'X-MBX-APIKEY': self.api_key}
            url = f"{self.base_url}/api/v3/account?{urlencode(data)}"
            
            print(f"🔧 Debug: Testing Binance connection to {url}")
            
            response = requests.get(url, headers=headers, timeout=10)
            print(f"🔧 Debug: Binance response status: {response.status_code}")
            
            if response.status_code == 200:
                print("✅ Binance connection successful")
                return True
            elif response.status_code == 401:
                raise Exception("Неверный API ключ или секрет")
            elif response.status_code == 403:
                raise Exception("Недостаточно прав у API ключа")
            else:
                print(f"🔧 Debug: Binance response text: {response.text}")
                raise Exception(f"Ошибка API: {response.status_code} - {response.text}")
                
        except requests.RequestException as e:
            print(f"🔧 Debug: Binance request error: {e}")
            raise Exception(f"Ошибка подключения: {e}")

    async def get_account_info(self) -> dict:
        timestamp = int(time.time() * 1000)
        data = {'timestamp': timestamp}
        
        signature = self._generate_signature(data)
        data['signature'] = signature
        
        headers = {'X-MBX-APIKEY': self.api_key}
        url = f"{self.base_url}/api/v3/account?{urlencode(data)}"
        
        print(f"🔧 Debug: Getting Binance account info from {url}")
        
        try:
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            data = response.json()
            print(f"🔧 Debug: Binance account data received: {len(data.get('balances', []))} balances")
            return data
        except requests.RequestException as e:
            print(f"🔧 Debug: Binance account error: {e}")
            raise Exception(f"API Error: {e}")

class BybitAPI:
    def __init__(self, api_key: str, api_secret: str):
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = 'https://api.bybit.com'

    def _generate_signature(self, timestamp: str, recv_window: str, params: str = "") -> str:
        """Правильная генерация подписи для Bybit v5 API"""
        signature_payload = timestamp + self.api_key + recv_window + params
        print(f"🔧 Debug: Signature payload: {signature_payload}")
        
        signature = hmac.new(
            bytes(self.api_secret, 'utf-8'),
            bytes(signature_payload, 'utf-8'), 
            hashlib.sha256
        ).hexdigest()
        
        print(f"🔧 Debug: Generated signature: {signature}")
        return signature

    async def test_connection(self) -> bool:
        """Проверяет валидность API ключей для Bybit"""
        try:
            recv_window = "5000"
            timestamp = str(int(time.time() * 1000))  # Миллисекунды!
            
            # Для GET запроса параметры должны быть в строке запроса
            params = "accountType=UNIFIED"
            signature = self._generate_signature(timestamp, recv_window, params)
            
            url = f"{self.base_url}/v5/account/wallet-balance?accountType=UNIFIED"
            headers = {
                'X-BAPI-API-KEY': self.api_key,
                'X-BAPI-RECV-WINDOW': recv_window,
                'X-BAPI-TIMESTAMP': timestamp,
                'X-BAPI-SIGN': signature,
                'Content-Type': 'application/json'
            }
            
            print(f"🔧 Debug: Bybit request URL: {url}")
            print(f"🔧 Debug: Bybit request headers: {headers}")
            
            response = requests.get(url, headers=headers, timeout=10)
            data = response.json()
            
            print(f"🔧 Debug: Bybit response status: {response.status_code}")
            print(f"🔧 Debug: Bybit response data: {data}")
            
            if data.get('retCode') == 0:
                print("✅ Bybit connection successful!")
                return True
            elif data.get('retCode') == 10001:
                raise Exception("Неверный API ключ")
            elif data.get('retCode') == 10002:
                raise Exception("Неверная подпись. Проверь secret key")
            elif data.get('retCode') == 10003:
                raise Exception("Недостаточно прав. Убедись что ключ имеет права на чтение")
            elif data.get('retCode') == 10004:
                # Пробуем с другим timestamp
                timestamp = str(int(time.time() * 1000) - 1000)  # Минус 1 секунда
                signature = self._generate_signature(timestamp, recv_window, params)
                
                headers['X-BAPI-TIMESTAMP'] = timestamp
                headers['X-BAPI-SIGN'] = signature
                
                response = requests.get(url, headers=headers, timeout=10)
                data = response.json()
                
                if data.get('retCode') == 0:
                    print("✅ Bybit connection successful (with adjusted timestamp)!")
                    return True
                else:
                    raise Exception(f"Ошибка timestamp: {data.get('retMsg')}")
            else:
                raise Exception(f"Ошибка API: {data.get('retMsg', 'Unknown error')}")
                
        except requests.RequestException as e:
            print(f"🔧 Debug: Bybit request error: {e}")
            raise Exception(f"Ошибка подключения: {e}")

    async def get_account_info(self) -> dict:
        """Получает реальную информацию о балансе на Bybit"""
        recv_window = "5000"
        timestamp = str(int(time.time() * 1000))
        
        params = "accountType=UNIFIED"
        signature = self._generate_signature(timestamp, recv_window, params)
        
        url = f"{self.base_url}/v5/account/wallet-balance?accountType=UNIFIED"
        headers = {
            'X-BAPI-API-KEY': self.api_key,
            'X-BAPI-RECV-WINDOW': recv_window,
            'X-BAPI-TIMESTAMP': timestamp,
            'X-BAPI-SIGN': signature,
            'Content-Type': 'application/json'
        }
        
        print(f"🔧 Debug: Getting real Bybit account data")
        
        try:
            response = requests.get(url, headers=headers, timeout=10)
            data = response.json()
            
            if data.get('retCode') != 0:
                raise Exception(f"API Error: {data.get('retMsg')}")
                
            print(f"🔧 Debug: Real Bybit data received: {data}")
            return data
            
        except requests.RequestException as e:
            print(f"🔧 Debug: Bybit account error: {e}")
            raise Exception(f"Ошибка получения данных: {e}")

class PortfolioTracker:
    def __init__(self, api_key: str, api_secret: str, exchange: str = 'binance'):
        self.api_key = api_key
        self.api_secret = api_secret
        self.exchange = exchange
        
        print(f"🔧 Debug: Creating tracker for {exchange} with key: {api_key[:10]}...")
        
        if exchange == 'binance':
            self.api = BinanceAPI(api_key, api_secret)
        elif exchange == 'bybit':
            self.api = BybitAPI(api_key, api_secret)
        else:
            raise Exception(f"Неподдерживаемая биржа: {exchange}")

    async def validate_api_keys(self) -> bool:
        """Проверяет валидность API ключей"""
        print(f"🔧 Debug: Validating API keys for {self.exchange}")
        return await self.api.test_connection()

    async def calculate_pnl(self) -> Tuple[float, float, float]:
        """Рассчитывает P&L портфеля"""
        try:
            print(f"🔧 Debug: Calculating P&L for {self.exchange}")
            account_info = await self.api.get_account_info()
            
            if self.exchange == 'binance':
                return await self._calculate_binance_pnl(account_info)
            elif self.exchange == 'bybit':
                return await self._calculate_bybit_pnl(account_info)
                
        except Exception as e:
            print(f"🔧 Debug: P&L calculation error: {e}")
            raise Exception(f"Ошибка расчета P&L: {e}")

    async def _calculate_binance_pnl(self, account_info: dict) -> Tuple[float, float, float]:
        """Расчет P&L для Binance"""
        print("🔧 Debug: Calculating Binance P&L")
        
        # Фильтруем только ненулевые балансы
        balances = [
            asset for asset in account_info['balances'] 
            if float(asset['free']) > 0 or float(asset['locked']) > 0
        ]
        
        print(f"🔧 Debug: Found {len(balances)} non-zero balances")
        
        total_balance = 0
        for balance in balances:
            asset = balance['asset']
            free = float(balance['free'])
            locked = float(balance['locked'])
            total = free + locked
            
            print(f"🔧 Debug: Asset {asset}: free={free}, locked={locked}")
            
            # Простая логика для демо
            if asset == 'USDT':
                total_balance += total
            elif asset == 'BTC':
                total_balance += total * 50000  # Примерная цена BTC
            elif asset == 'ETH':
                total_balance += total * 3000   # Примерная цена ETH
            else:
                total_balance += total * 1.0    # Для остальных монет
        
        # Для демо - начальные инвестиции 1000
        initial_investment = 1000
        pnl_absolute = total_balance - initial_investment
        pnl_percentage = (pnl_absolute / initial_investment) * 100 if initial_investment > 0 else 0
        
        print(f"🔧 Debug: Binance total balance: ${total_balance:.2f}, P&L: ${pnl_absolute:.2f}")
        
        return total_balance, pnl_absolute, pnl_percentage

    async def _calculate_bybit_pnl(self, account_info: dict) -> Tuple[float, float, float]:
        """Расчет P&L для Bybit"""
        print("🔧 Debug: Calculating Bybit P&L")
        
        try:
            result = account_info.get('result', {})
            wallet_list = result.get('list', [])
            
            print(f"🔧 Debug: Bybit wallet list: {wallet_list}")
            
            if not wallet_list:
                raise Exception("Нет данных о балансе от Bybit")
            
            # Берем первый кошелек (UNIFIED)
            wallet = wallet_list[0]
            total_balance = float(wallet.get('totalWalletBalance', 0))
            
            print(f"🔧 Debug: Bybit total wallet balance: {total_balance}")
            
            # Для демо - начальные инвестиции 1000
            initial_investment = 1000
            pnl_absolute = total_balance - initial_investment
            pnl_percentage = (pnl_absolute / initial_investment) * 100 if initial_investment > 0 else 0
            
            print(f"🔧 Debug: Bybit total balance: ${total_balance:.2f}, P&L: ${pnl_absolute:.2f}")
            
            return total_balance, pnl_absolute, pnl_percentage
            
        except Exception as e:
            print(f"🔧 Debug: Bybit P&L calculation error: {e}")
            raise Exception(f"Ошибка обработки данных Bybit: {e}")