import asyncio
import logging
import sqlite3
from datetime import datetime, timedelta
import aiohttp
import pandas as pd
import numpy as np
from aiogram import Bot, Dispatcher
from aiogram.types import Message
import json

# === НАСТРОЙКИ - ЗАПОЛНИТЕ ЭТИ ДАННЫЕ ===
TELEGRAM_BOT_TOKEN = "7675837980:AAGlp2hHKVvz8aDXjmu8JflekUZ_7emrYA4"
TELEGRAM_CHAT_ID = "477930943"
# ========================================

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация бота
bot = Bot(token=TELEGRAM_BOT_TOKEN)
dp = Dispatcher()

class CryptoMonitor:
    def __init__(self, bot_instance):
        self.bot = bot_instance
        self.volatility_threshold = 5
        self.volume_threshold = 200
        self.session = None
        self.monitored_coins = {
            'BTCUSDT': 'bitcoin',
            'ETHUSDT': 'ethereum', 
            'DOGEUSDT': 'dogecoin',
            'SHIBUSDT': 'shiba-inu',
            'ADAUSDT': 'cardano'
        }
        
    async def init_session(self):
        self.session = aiohttp.ClientSession()

    async def fetch_binance_data(self, symbol):
        """Получение данных с Binance API"""
        try:
            url = f"https://api.binance.com/api/v3/ticker/24hr?symbol={symbol}"
            async with self.session.get(url) as response:
                if response.status == 200:
                    return await response.json()
                return None
        except Exception as e:
            logger.error(f"Binance API error for {symbol}: {e}")
            return None

    async def fetch_coingecko_data(self, coin_id):
        """Получение данных с CoinGecko API"""
        try:
            url = f"https://api.coingecko.com/api/v3/coins/{coin_id}"
            async with self.session.get(url) as response:
                if response.status == 200:
                    return await response.json()
                return None
        except Exception as e:
            logger.error(f"CoinGecko API error for {coin_id}: {e}")
            return None

    async def analyze_price_movement(self, symbol):
        """Анализ ценовых движений"""
        data = await self.fetch_binance_data(symbol)
        if not data:
            return None

        try:
            price_change = float(data['priceChangePercent'])
            volume_change = await self.calculate_volume_change(symbol)
            current_price = float(data['lastPrice'])
            
            alerts = []
            
            # Проверка изменения цены
            if abs(price_change) > self.volatility_threshold:
                alerts.append(f"💰 Цена изменилась на {price_change:.2f}%")
            
            # Проверка изменения объема
            if volume_change > self.volume_threshold:
                alerts.append(f"📈 Объем вырос на {volume_change:.1f}%")
            
            # Проверка волатильности
            volatility = await self.calculate_volatility(symbol)
            if volatility > 10:  # Высокая волатильность
                alerts.append(f"⚡ Высокая волатильность: {volatility:.1f}%")
            
            return {
                'alerts': alerts,
                'price_change': price_change,
                'volume_change': volume_change,
                'current_price': current_price,
                'volatility': volatility
            }
        except Exception as e:
            logger.error(f"Analysis error for {symbol}: {e}")
            return None

    async def calculate_volume_change(self, symbol):
        """Расчет изменения объема торгов"""
        try:
            url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval=1h&limit=4"
            async with self.session.get(url) as response:
                klines = await response.json()
            
            if len(klines) < 4:
                return 0
            
            # Сравниваем объем последних 2 часов с предыдущими 2 часами
            recent_volume = sum(float(k[5]) for k in klines[-2:])
            previous_volume = sum(float(k[5]) for k in klines[-4:-2])
            
            if previous_volume == 0:
                return 0
                
            return ((recent_volume - previous_volume) / previous_volume) * 100
            
        except Exception as e:
            logger.error(f"Volume calculation error: {e}")
            return 0

    async def calculate_volatility(self, symbol):
        """Расчет волатильности на основе стандартного отклонения"""
        try:
            url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval=1h&limit=24"
            async with self.session.get(url) as response:
                klines = await response.json()
            
            prices = [float(k[4]) for k in klines]  # Цены закрытия
            returns = np.diff(prices) / prices[:-1] * 100  # Процентные изменения
            
            if len(returns) > 0:
                volatility = np.std(returns)
                return volatility
            return 0
            
        except Exception as e:
            logger.error(f"Volatility calculation error: {e}")
            return 0

    async def monitor_news_sentiment(self, coin_name):
        """Упрощенный мониторинг новостей (заглушка)"""
        # В реальном приложении здесь будет интеграция с новостными API
        news_keywords = [
            "launch", "partnership", "announcement", "listing",
            "mainnet", "airdrop", "token", "blockchain"
        ]
        
        # Случайная генерация новостных событий для демонстрации
        import random
        if random.random() < 0.3:  # 30% шанс сгенерировать "новость"
            keyword = random.choice(news_keywords)
            sentiment = random.uniform(-1, 1)
            return {
                'snippet': f"Обнаружено упоминание: {keyword}",
                'sentiment': sentiment,
                'importance': abs(sentiment)
            }
        
        return None

    async def check_insider_mentions(self, coin_name):
        """Проверка упоминаний известных личностей (заглушка)"""
        influencers = {
            "Elon Musk": ["doge", "dogecoin", "shib", "shiba"],
            "Vitalik Buterin": ["ethereum", "eth", "layer2", "defi"],
            "Changpeng Zhao": ["binance", "bnb", "exchange", "listing"]
        }
        
        # Случайная генерация упоминаний для демонстрации
        import random
        if random.random() < 0.2:  # 20% шанс сгенерировать упоминание
            influencer = random.choice(list(influencers.keys()))
            topics = influencers[influencer]
            topic = random.choice(topics)
            return f"🎤 {influencer} упомянул {topic}"
        
        return None

    async def send_alert(self, symbol, analysis_data, news_data=None, mention_data=None):
        """Отправка уведомления в Telegram"""
        try:
            coin_name = symbol.replace('USDT', '')
            message = f"🚨 **ALERT: {coin_name}**\n\n"
            
            # Добавляем информацию о цене
            if analysis_data:
                message += f"💰 **Цена:** ${analysis_data['current_price']:,.2f}\n"
                message += f"📊 **Изменение цены:** {analysis_data['price_change']:+.2f}%\n"
                message += f"📈 **Изменение объема:** {analysis_data['volume_change']:+.1f}%\n"
                message += f"⚡ **Волатильность:** {analysis_data['volatility']:.1f}%\n\n"
            
            # Добавляем алерты
            if analysis_data.get('alerts'):
                message += "🔔 **Обнаружены аномалии:**\n"
                for alert in analysis_data['alerts']:
                    message += f"• {alert}\n"
                message += "\n"
            
            # Добавляем новости
            if news_data:
                sentiment_emoji = "😊" if news_data['sentiment'] > 0.3 else "😐" if news_data['sentiment'] > -0.3 else "😞"
                message += f"📰 **Новости:** {news_data['snippet']}\n"
                message += f"🎭 **Тональность:** {sentiment_emoji} ({news_data['sentiment']:.2f})\n\n"
            
            # Добавляем упоминания
            if mention_data:
                message += f"👥 **Социальные медиа:** {mention_data}\n\n"
            
            message += f"⏰ **Время:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            
            await self.bot.send_message(
                TELEGRAM_CHAT_ID, 
                message, 
                parse_mode='Markdown'
            )
            logger.info(f"Alert sent for {symbol}")
            
        except Exception as e:
            logger.error(f"Error sending alert: {e}")

    async def monitor_cryptocurrencies(self):
        """Основной цикл мониторинга"""
        logger.info("Starting cryptocurrency monitoring...")
        
        while True:
            try:
                for symbol, coin_id in self.monitored_coins.items():
                    try:
                        # Анализ ценовых движений
                        analysis_data = await self.analyze_price_movement(symbol)
                        
                        if analysis_data and analysis_data.get('alerts'):
                            # Мониторинг новостей при обнаружении аномалий
                            news_data = await self.monitor_news_sentiment(coin_id)
                            mention_data = await self.check_insider_mentions(coin_id)
                            
                            await self.send_alert(
                                symbol, 
                                analysis_data, 
                                news_data, 
                                mention_data
                            )
                        
                        # Задержка между запросами к разным монетам
                        await asyncio.sleep(2)
                        
                    except Exception as e:
                        logger.error(f"Error monitoring {symbol}: {e}")
                        await asyncio.sleep(5)
                
                # Пауза между полными циклами проверки
                logger.info("Monitoring cycle completed. Waiting 60 seconds...")
                await asyncio.sleep(60)
                
            except Exception as e:
                logger.error(f"Monitoring cycle error: {e}")
                await asyncio.sleep(30)

async def main():
    """Основная функция"""
    monitor = CryptoMonitor(bot)
    await monitor.init_session()
    
    try:
        # Отправляем стартовое сообщение
        await bot.send_message(
            TELEGRAM_CHAT_ID, 
            "🔮 **Мониторинг криптовалют запущен!**\n"
            "Отслеживаю: BTC, ETH, DOGE, SHIB, ADA\n"
            "Буду уведомлять о резких изменениях цен и объема.",
            parse_mode='Markdown'
        )
        
        # Запускаем мониторинг
        await monitor.monitor_cryptocurrencies()
        
    except KeyboardInterrupt:
        logger.info("Monitoring stopped by user")
    except Exception as e:
        logger.error(f"Main function error: {e}")
    finally:
        await monitor.session.close()
        await bot.session.close()

if __name__ == '__main__':
    # Проверка настроек
    if TELEGRAM_BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN" or TELEGRAM_CHAT_ID == "YOUR_CHAT_ID":
        print("❌ Пожалуйста, настройте TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID в коде!")
        exit(1)
    
    asyncio.run(main())
