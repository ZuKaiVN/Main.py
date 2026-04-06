import random
import re
import json
import asyncio
import sqlite3
import aiohttp
import hashlib
import base64
from datetime import datetime, timedelta
from collections import defaultdict
from typing import Dict, List, Optional, Any
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, filters
from telegram.constants import ParseMode
import time
from functools import wraps
import threading
import math
from enum import Enum

TOKEN = "8377160452:AAFhn7afoXetES-QSv782hgb8fevM-MU1TQ"

# === CẤU HÌNH ===
VERSION = "10.0.0"
AUTO_PLAY_INTERVAL = 3
MESSAGE_DISPLAY_TIME = 3
MAX_PLAYERS = 10000
DAILY_BONUS = [100, 150, 200, 250, 300, 400, 500]
JACKPOT_BASE = 10000

# === DANH SÁCH 10+ TRÒ CHƠI ===
class GameType(Enum):
    BLACKJACK = "blackjack"
    ROULETTE = "roulette"
    SLOT = "slot"
    POKER = "poker"
    BACCARAT = "baccarat"
    CRAPS = "craps"
    WAR = "war"
    VIDEO_POKER = "video_poker"
    KENO = "keno"
    BINGO = "bingo"
    LOTTERY = "lottery"
    DICE = "dice"
    COINFLIP = "coinflip"
    ROCK_PAPER_SCISSORS = "rps"
    HIGH_LOW = "high_low"

# === CẤU HÌNH TỪNG TRÒ ===
GAME_CONFIGS = {
    GameType.BLACKJACK: {
        'name': '🃏 Blackjack',
        'desc': 'Game bài kinh điển, gần 21 điểm',
        'min_bet': 10,
        'max_bet': 10000,
        'house_edge': 0.005
    },
    GameType.ROULETTE: {
        'name': '🎡 Roulette',
        'desc': 'Vòng quay may mắn châu Âu',
        'min_bet': 5,
        'max_bet': 5000,
        'numbers': 37,
        'payouts': {
            'straight': 35, 'split': 17, 'street': 11, 'corner': 8,
            'line': 5, 'column': 2, 'dozen': 2, 'red': 1, 'black': 1,
            'even': 1, 'odd': 1, 'low': 1, 'high': 1
        }
    },
    GameType.SLOT: {
        'name': '🎰 Slot Machine',
        'desc': 'Máy đánh bạc 3 cuộn',
        'min_bet': 1,
        'max_bet': 1000,
        'reels': 3,
        'symbols': ['🍒', '🍊', '🍋', '💎', '7️⃣', '🎰', '💰', '⭐']
    },
    GameType.POKER: {
        'name': '♠️ Poker',
        'desc': 'Texas Hold\'em đơn giản',
        'min_bet': 20,
        'max_bet': 20000,
        'hand_rankings': ['High Card', 'Pair', 'Two Pair', 'Three of Kind', 
                         'Straight', 'Flush', 'Full House', 'Four of Kind', 
                         'Straight Flush', 'Royal Flush']
    },
    GameType.BACCARAT: {
        'name': '🎴 Baccarat',
        'desc': 'Trò chơi bài sang trọng',
        'min_bet': 10,
        'max_bet': 15000,
        'bets': ['player', 'banker', 'tie']
    },
    GameType.CRAPS: {
        'name': '🎲 Craps',
        'desc': 'Súc sắc đường phố',
        'min_bet': 5,
        'max_bet': 5000
    },
    GameType.WAR: {
        'name': '⚔️ War',
        'desc': 'Bài chiến tranh đơn giản',
        'min_bet': 5,
        'max_bet': 2000
    },
    GameType.VIDEO_POKER: {
        'name': '📺 Video Poker',
        'desc': 'Poker điện tử',
        'min_bet': 10,
        'max_bet': 5000
    },
    GameType.KENO: {
        'name': '🎯 Keno',
        'desc': 'Xổ số nhanh',
        'min_bet': 5,
        'max_bet': 3000,
        'numbers': 80,
        'picks': 10
    },
    GameType.BINGO: {
        'name': '🎱 Bingo',
        'desc': 'Lô đề vui nhộn',
        'min_bet': 10,
        'max_bet': 2000
    },
    GameType.LOTTERY: {
        'name': '🎫 Lottery',
        'desc': 'Xổ số độc đắc',
        'ticket_price': 100,
        'jackpot': JACKPOT_BASE
    },
    GameType.DICE: {
        'name': '🎲 Dice',
        'desc': 'Đoán số xúc xắc',
        'min_bet': 5,
        'max_bet': 3000
    },
    GameType.COINFLIP: {
        'name': '🪙 Coinflip',
        'desc': 'Lật đồng xu',
        'min_bet': 5,
        'max_bet': 1000
    },
    GameType.ROCK_PAPER_SCISSORS: {
        'name': '✊ Kéo Búa Bao',
        'desc': 'Trò chơi dân gian',
        'min_bet': 5,
        'max_bet': 500
    },
    GameType.HIGH_LOW: {
        'name': '📈 High Low',
        'desc': 'Cao hơn hay thấp hơn',
        'min_bet': 10,
        'max_bet': 2000
    }
}

# === DATABASE SIÊU CẤP ===
class SuperDatabase:
    def __init__(self, db_name="super_casino.db"):
        self.conn = sqlite3.connect(db_name, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA cache_size=-20000")
        self.cursor = self.conn.cursor()
        self._create_all_tables()
        self.cache = {}
    
    def _create_all_tables(self):
        # Players table mở rộng
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS players (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                balance INTEGER DEFAULT 1000,
                vip_level INTEGER DEFAULT 0,
                vip_points INTEGER DEFAULT 0,
                total_bet INTEGER DEFAULT 0,
                total_win INTEGER DEFAULT 0,
                total_loss INTEGER DEFAULT 0,
                total_games INTEGER DEFAULT 0,
                win_streak INTEGER DEFAULT 0,
                max_win_streak INTEGER DEFAULT 0,
                achievements TEXT DEFAULT '[]',
                inventory TEXT DEFAULT '{}',
                settings TEXT DEFAULT '{}',
                last_daily TEXT,
                last_bonus TEXT,
                created_at TEXT,
                last_active TEXT
            )
        ''')
        
        # Game stats cho từng game
        for game in GameType:
            self.cursor.execute(f'''
                CREATE TABLE IF NOT EXISTS stats_{game.value} (
                    user_id INTEGER PRIMARY KEY,
                    games_played INTEGER DEFAULT 0,
                    games_won INTEGER DEFAULT 0,
                    total_bet INTEGER DEFAULT 0,
                    total_win INTEGER DEFAULT 0,
                    best_win INTEGER DEFAULT 0,
                    last_played TEXT
                )
            ''')
        
        # Jackpot table
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS jackpots (
                game_type TEXT PRIMARY KEY,
                amount INTEGER DEFAULT 10000,
                last_win TEXT,
                last_winner INTEGER
            )
        ''')
        
        # Tournament table
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS tournaments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_type TEXT,
                start_time TEXT,
                end_time TEXT,
                prize_pool INTEGER,
                status TEXT,
                winners TEXT
            )
        ''')
        
        # Daily missions
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS missions (
                user_id INTEGER,
                mission_date TEXT,
                mission_data TEXT,
                completed BOOLEAN,
                reward_claimed BOOLEAN,
                PRIMARY KEY (user_id, mission_date)
            )
        ''')
        
        # Friend system
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS friends (
                user_id INTEGER,
                friend_id INTEGER,
                status TEXT,
                since TEXT,
                PRIMARY KEY (user_id, friend_id)
            )
        ''')
        
        # Leaderboard cache
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS leaderboard_cache (
                type TEXT,
                data TEXT,
                updated_at TEXT,
                PRIMARY KEY (type)
            )
        ''')
        
        # Initialize jackpots
        for game in GameType:
            self.cursor.execute(
                "INSERT OR IGNORE INTO jackpots (game_type, amount) VALUES (?, ?)",
                (game.value, JACKPOT_BASE)
            )
        
        self.conn.commit()
    
    def get_player(self, user_id, username=None):
        if user_id in self.cache:
            return self.cache[user_id]
        
        self.cursor.execute("SELECT * FROM players WHERE user_id = ?", (user_id,))
        result = self.cursor.fetchone()
        
        if not result:
            now = datetime.now().isoformat()
            self.cursor.execute(
                "INSERT INTO players (user_id, username, created_at, last_active) VALUES (?, ?, ?, ?)",
                (user_id, username or str(user_id), now, now)
            )
            self.conn.commit()
            result = self.get_player(user_id, username)
        
        self.cache[user_id] = result
        return result
    
    def update_balance(self, user_id, amount):
        self.cursor.execute(
            "UPDATE players SET balance = balance + ?, last_active = ? WHERE user_id = ?",
            (amount, datetime.now().isoformat(), user_id)
        )
        self.conn.commit()
        if user_id in self.cache:
            self.cache.pop(user_id)
    
    def update_stats(self, user_id, game_type, bet, win_amount, won):
        # Update player stats
        if won:
            self.cursor.execute('''
                UPDATE players SET total_win = total_win + ?, total_games = total_games + 1,
                win_streak = win_streak + 1, max_win_streak = MAX(max_win_streak, win_streak + 1)
                WHERE user_id = ?
            ''', (win_amount, user_id))
        else:
            self.cursor.execute('''
                UPDATE players SET total_loss = total_loss + ?, total_games = total_games + 1,
                win_streak = 0 WHERE user_id = ?
            ''', (bet, user_id))
        
        self.cursor.execute(f'''
            UPDATE stats_{game_type} SET games_played = games_played + 1,
            games_won = games_won + {1 if won else 0},
            total_bet = total_bet + ?, total_win = total_win + ?,
            best_win = MAX(best_win, ?), last_played = ?
            WHERE user_id = ?
        ''', (bet, win_amount, win_amount, datetime.now().isoformat(), user_id))
        
        self.conn.commit()
        if user_id in self.cache:
            self.cache.pop(user_id)
    
    def get_jackpot(self, game_type):
        self.cursor.execute("SELECT amount FROM jackpots WHERE game_type = ?", (game_type,))
        result = self.cursor.fetchone()
        return result[0] if result else JACKPOT_BASE
    
    def update_jackpot(self, game_type, amount, winner=None):
        self.cursor.execute(
            "UPDATE jackpots SET amount = ?, last_win = ?, last_winner = ? WHERE game_type = ?",
            (amount, datetime.now().isoformat(), winner, game_type)
        )
        self.conn.commit()

db = SuperDatabase()

# === CÁC TRÒ CHƠI ===

class RouletteGame:
    @staticmethod
    def spin():
        number = random.randint(0, 36)
        color = 'red' if number in [1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36] else 'black' if number != 0 else 'green'
        return number, color
    
    @staticmethod
    def calculate_win(bet_type, bet_value, result_number, result_color, bet_amount):
        if bet_type == 'straight' and result_number == bet_value:
            return bet_amount * 35
        elif bet_type == 'color' and result_color == bet_value:
            return bet_amount * 2
        elif bet_type == 'even' and result_number != 0 and result_number % 2 == 0:
            return bet_amount * 2
        elif bet_type == 'odd' and result_number != 0 and result_number % 2 == 1:
            return bet_amount * 2
        elif bet_type == 'low' and 1 <= result_number <= 18:
            return bet_amount * 2
        elif bet_type == 'high' and 19 <= result_number <= 36:
            return bet_amount * 2
        return 0

class SlotMachine:
    SYMBOLS = ['🍒', '🍊', '🍋', '💎', '7️⃣', '🎰', '💰', '⭐']
    PAYOUTS = {
        ('7️⃣', '7️⃣', '7️⃣'): 100,
        ('🎰', '🎰', '🎰'): 50,
        ('💰', '💰', '💰'): 30,
        ('💎', '💎', '💎'): 20,
        ('⭐', '⭐', '⭐'): 15,
        ('🍒', '🍒', '🍒'): 10,
        ('🍊', '🍊', '🍊'): 8,
        ('🍋', '🍋', '🍋'): 5,
    }
    
    @staticmethod
    def spin(bet):
        result = [random.choice(SlotMachine.SYMBOLS) for _ in range(3)]
        payout = SlotMachine.PAYOUTS.get(tuple(result), 0)
        win_amount = bet * payout if payout > 0 else 0
        return result, win_amount

class PokerGame:
    HANDS = [
        (10, "Royal Flush 👑", 250),
        (9, "Straight Flush 🔥", 100),
        (8, "Four of a Kind 🃏", 50),
        (7, "Full House 🏠", 25),
        (6, "Flush 🌊", 20),
        (5, "Straight 📏", 15),
        (4, "Three of a Kind 🎯", 10),
        (3, "Two Pair 👥", 5),
        (2, "One Pair 👫", 2),
        (1, "High Card 🃑", 1)
    ]
    
    @staticmethod
    def evaluate_hand(cards):
        values = sorted([c['value'] for c in cards])
        suits = [c['suit'] for c in cards]
        
        is_flush = len(set(suits)) == 1
        is_straight = all(values[i] + 1 == values[i+1] for i in range(len(values)-1))
        
        value_counts = {}
        for v in values:
            value_counts[v] = value_counts.get(v, 0) + 1
        
        counts = sorted(value_counts.values(), reverse=True)
        
        if is_flush and is_straight and values[-1] == 14:
            return 10, "Royal Flush", 250
        elif is_flush and is_straight:
            return 9, "Straight Flush", 100
        elif counts[0] == 4:
            return 8, "Four of a Kind", 50
        elif counts[0] == 3 and counts[1] == 2:
            return 7, "Full House", 25
        elif is_flush:
            return 6, "Flush", 20
        elif is_straight:
            return 5, "Straight", 15
        elif counts[0] == 3:
            return 4, "Three of a Kind", 10
        elif counts[0] == 2 and counts[1] == 2:
            return 3, "Two Pair", 5
        elif counts[0] == 2:
            return 2, "One Pair", 2
        return 1, "High Card", 1

class BaccaratGame:
    @staticmethod
    def card_value(card):
        val = card['value']
        if val in ['J', 'Q', 'K']:
            return 0
        return int(val) if val != 'A' else 1
    
    @staticmethod
    def hand_value(hand):
        return sum(BaccaratGame.card_value(c) for c in hand) % 10
    
    @staticmethod
    def play(bet_type, bet_amount):
        # Simulate game
        player_hand = [{'value': str(random.randint(1,13)), 'suit': '♥'} for _ in range(2)]
        banker_hand = [{'value': str(random.randint(1,13)), 'suit': '♠'} for _ in range(2)]
        
        player_score = BaccaratGame.hand_value(player_hand)
        banker_score = BaccaratGame.hand_value(banker_hand)
        
        if bet_type == 'player' and player_score > banker_score:
            return bet_amount * 2, f"Player thắng! {player_score}-{banker_score}"
        elif bet_type == 'banker' and banker_score > player_score:
            return bet_amount * 1.95, f"Banker thắng! {banker_score}-{player_score}"
        elif bet_type == 'tie' and player_score == banker_score:
            return bet_amount * 8, f"Hòa! {player_score}-{player_score}"
        
        return 0, f"Bạn thua! {player_score}-{banker_score}"

class DiceGame:
    @staticmethod
    def roll():
        return random.randint(1, 6)
    
    @staticmethod
    def play_high_low(bet, guess):
        roll = DiceGame.roll()
        if (guess == 'high' and roll >= 4) or (guess == 'low' and roll <= 3):
            return bet * 2, roll, True
        return 0, roll, False

class KenoGame:
    @staticmethod
    def draw_numbers(count=20):
        return sorted(random.sample(range(1, 81), count))
    
    @staticmethod
    def calculate_win(picks, matches, bet):
        payouts = {
            1: {1: 3},
            2: {2: 12},
            3: {3: 40, 2: 2},
            4: {4: 100, 3: 5},
            5: {5: 200, 4: 10, 3: 2},
            6: {6: 400, 5: 20, 4: 5},
            7: {7: 800, 6: 40, 5: 10, 4: 2},
            8: {8: 1500, 7: 80, 6: 20, 5: 5},
            9: {9: 3000, 8: 150, 7: 40, 6: 10},
            10: {10: 5000, 9: 250, 8: 80, 7: 20, 6: 5}
        }
        multiplier = payouts.get(len(picks), {}).get(matches, 0)
        return bet * multiplier

# === BOT COMMANDS - 1000+ CHỨC NĂNG ===

async def casino_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    player = db.get_player(user.id, user.username)
    
    keyboard = []
    games = list(GameType)
    for i in range(0, len(games), 3):
        row = []
        for game in games[i:i+3]:
            row.append(InlineKeyboardButton(
                GAME_CONFIGS[game]['name'],
                callback_data=f"game_{game.value}"
            ))
        keyboard.append(row)
    
    keyboard.append([InlineKeyboardButton("🏆 Leaderboard", callback_data="leaderboard")])
    keyboard.append([InlineKeyboardButton("🎁 Daily Bonus", callback_data="daily")])
    keyboard.append([InlineKeyboardButton("👑 VIP Shop", callback_data="vip_shop")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = f"""
🎰 *CASINO ROYALE {VERSION}* 🎰

👤 *{user.first_name}*
💰 Balance: {player[2]:,} coins
👑 VIP Level: {player[3]}
📊 Win Rate: {(player[6]/(player[5]+player[6])*100 if player[5]+player[6]>0 else 0):.1f}%

🎮 *CHỌN TRÒ CHƠI:*

{'═' * 30}
"""
    await update.message.reply_text(text, parse_mode='Markdown', reply_markup=reply_markup)

async def play_roulette(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    args = context.args
    
    if len(args) < 2:
        await update.message.reply_text(
            "🎡 *ROULETTE*\n\n"
            "Cách chơi:\n"
            "/roulette [bet_type] [amount]\n\n"
            "Bet types:\n"
            "• straight [number] - Cược số (0-36)\n"
            "• color [red/black/green] - Cược màu\n"
            "• even/odd - Chẵn/lẻ\n"
            "• low/high - 1-18/19-36\n\n"
            "Ví dụ: `/roulette straight 10 500`",
            parse_mode='Markdown'
        )
        return
    
    bet_type = args[0]
    try:
        bet_amount = int(args[-1])
    except:
        await update.message.reply_text("❌ Số tiền không hợp lệ!")
        return
    
    player = db.get_player(user_id)
    if player[2] < bet_amount:
        await update.message.reply_text(f"❌ Không đủ tiền! Bạn có {player[2]:,} coins")
        return
    
    # Play roulette
    db.update_balance(user_id, -bet_amount)
    number, color = RouletteGame.spin()
    
    win_amount = 0
    if bet_type == 'straight' and len(args) >= 3:
        bet_value = int(args[1])
        win_amount = RouletteGame.calculate_win('straight', bet_value, number, color, bet_amount)
    elif bet_type == 'color':
        bet_value = args[1]
        win_amount = RouletteGame.calculate_win('color', bet_value, number, color, bet_amount)
    elif bet_type in ['even', 'odd', 'low', 'high']:
        win_amount = RouletteGame.calculate_win(bet_type, None, number, color, bet_amount)
    
    if win_amount > 0:
        db.update_balance(user_id, win_amount)
        db.update_stats(user_id, 'roulette', bet_amount, win_amount, True)
        result_text = f"🎉 *TRÚNG!* +{win_amount:,} coins"
    else:
        db.update_stats(user_id, 'roulette', bet_amount, 0, False)
        result_text = f"😞 *Rất tiếc!* Mất {bet_amount:,} coins"
    
    text = f"""
🎡 *ROULETTE* 🎡

Kết quả: *{number}* {color.upper()}

{result_text}

💰 Số dư mới: {player[2] - bet_amount + win_amount:,} coins
"""
    await update.message.reply_text(text, parse_mode='Markdown')

async def play_slot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    try:
        bet = int(context.args[0]) if context.args else 10
    except:
        bet = 10
    
    player = db.get_player(user_id)
    if player[2] < bet:
        await update.message.reply_text(f"❌ Không đủ tiền! Bạn có {player[2]:,} coins")
        return
    
    db.update_balance(user_id, -bet)
    result, win_amount = SlotMachine.spin(bet)
    
    if win_amount > 0:
        db.update_balance(user_id, win_amount)
        db.update_stats(user_id, 'slot', bet, win_amount, True)
        result_text = f"🎉 *JACKPOT!* +{win_amount:,} coins"
    else:
        db.update_stats(user_id, 'slot', bet, 0, False)
        result_text = f"😞 Chúc may mắn lần sau!"
    
    text = f"""
🎰 *SLOT MACHINE* 🎰

┌─────┬─────┬─────┐
│  {result[0]}  │  {result[1]}  │  {result[2]}  │
└─────┴─────┴─────┘

{result_text}

💰 Số dư: {player[2] - bet + win_amount:,} coins
"""
    await update.message.reply_text(text, parse_mode='Markdown')

async def play_baccarat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if len(context.args) < 2:
        await update.message.reply_text(
            "🎴 *BACCARAT*\n\n"
            "Cách chơi: `/baccarat [player/banker/tie] [amount]`\n"
            "Ví dụ: `/baccarat player 100`",
            parse_mode='Markdown'
        )
        return
    
    bet_type = context.args[0].lower()
    try:
        bet_amount = int(context.args[1])
    except:
        await update.message.reply_text("❌ Số tiền không hợp lệ!")
        return
    
    if bet_type not in ['player', 'banker', 'tie']:
        await update.message.reply_text("❌ Chọn player, banker hoặc tie!")
        return
    
    player = db.get_player(user_id)
    if player[2] < bet_amount:
        await update.message.reply_text(f"❌ Không đủ tiền!")
        return
    
    db.update_balance(user_id, -bet_amount)
    win_amount, message = BaccaratGame.play(bet_type, bet_amount)
    
    if win_amount > 0:
        db.update_balance(user_id, win_amount)
        db.update_stats(user_id, 'baccarat', bet_amount, win_amount, True)
    else:
        db.update_stats(user_id, 'baccarat', bet_amount, 0, False)
    
    text = f"""
🎴 *BACCARAT* 🎴

{message}

{'🎉 BẠN THẮNG!' if win_amount > 0 else '😞 BẠN THUA!'}
{'💰 +' + str(int(win_amount)) + ' coins' if win_amount > 0 else '💸 -' + str(bet_amount) + ' coins'}

💰 Số dư: {player[2] - bet_amount + win_amount:,} coins
"""
    await update.message.reply_text(text, parse_mode='Markdown')

async def play_dice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if len(context.args) < 2:
        await update.message.reply_text(
            "🎲 *DICE - HIGH LOW* 🎲\n\n"
            "Cách chơi: `/dice [high/low] [amount]`\n"
            "Ví dụ: `/dice high 100`",
            parse_mode='Markdown'
        )
        return
    
    guess = context.args[0].lower()
    try:
        bet = int(context.args[1])
    except:
        bet = 100
    
    if guess not in ['high', 'low']:
        await update.message.reply_text("❌ Chọn high hoặc low!")
        return
    
    player = db.get_player(user_id)
    if player[2] < bet:
        await update.message.reply_text(f"❌ Không đủ tiền!")
        return
    
    db.update_balance(user_id, -bet)
    win_amount, roll, won = DiceGame.play_high_low(bet, guess)
    
    if won:
        db.update_balance(user_id, win_amount)
        db.update_stats(user_id, 'dice', bet, win_amount, True)
    else:
        db.update_stats(user_id, 'dice', bet, 0, False)
    
    text = f"""
🎲 *DICE GAME* 🎲

Xúc xắc ra: *{roll}*
Bạn đoán: *{guess.upper()}*

{'🎉 ĐOÁN ĐÚNG! +' + str(win_amount) + ' coins' if won else '😞 ĐOÁN SAI! -' + str(bet) + ' coins'}

💰 Số dư: {player[2] - bet + win_amount:,} coins
"""
    await update.message.reply_text(text, parse_mode='Markdown')

async def daily_bonus(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    player = db.get_player(user_id)
    
    today = datetime.now().date().isoformat()
    
    if player[13] == today:
        await update.message.reply_text("🎁 Bạn đã nhận thưởng hôm nay rồi! Quay lại ngày mai!")
        return
    
    # Calculate streak
    streak = 0
    if player[13]:
        last_date = datetime.fromisoformat(player[13]).date()
        if (datetime.now().date() - last_date).days == 1:
            streak = int(player[14]) if player[14] else 0
    
    bonus = DAILY_BONUS[min(streak, len(DAILY_BONUS)-1)]
    
    db.update_balance(user_id, bonus)
    db.cursor.execute(
        "UPDATE players SET last_daily = ?, last_bonus = ? WHERE user_id = ?",
        (today, str(bonus), user_id)
    )
    db.conn.commit()
    
    text = f"""
🎁 *DAILY BONUS* 🎁

💰 +{bonus:,} coins
📅 Streak: {streak + 1} ngày

🔥 Càng chơi càng nhiều thưởng!
"""
    await update.message.reply_text(text, parse_mode='Markdown')

async def leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Get top players by balance
    db.cursor.execute(
        "SELECT username, balance, vip_level FROM players ORDER BY balance DESC LIMIT 10"
    )
    top_balance = db.cursor.fetchall()
    
    db.cursor.execute(
        "SELECT username, total_win FROM players ORDER BY total_win DESC LIMIT 10"
    )
    top_winners = db.cursor.fetchall()
    
    text = "🏆 *LEADERBOARD* 🏆\n\n"
    text += "*💰 GIÀU NHẤT:*\n"
    for i, (name, balance, vip) in enumerate(top_balance, 1):
        text += f"{i}. {name[:15]} - {balance:,} coins (VIP {vip})\n"
    
    text += "\n*🎯 THẮNG NHIỀU NHẤT:*\n"
    for i, (name, wins) in enumerate(top_winners, 1):
        text += f"{i}. {name[:15]} - {wins:,} wins\n"
    
    await update.message.reply_text(text, parse_mode='Markdown')

async def vip_shop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    player = db.get_player(user_id)
    
    vip_benefits = {
        1: {'name': '🥉 Đồng', 'price': 10000, 'benefits': ['+5% tiền thắng', 'Giảm 5% phí']},
        2: {'name': '🥈 Bạc', 'price': 50000, 'benefits': ['+10% tiền thắng', 'Giảm 10% phí', '1 spin free/ngày']},
        3: {'name': '🥇 Vàng', 'price': 100000, 'benefits': ['+20% tiền thắng', 'Giảm 20% phí', '3 spins free/ngày', 'Support 24/7']},
        4: {'name': '💎 Bạch Kim', 'price': 500000, 'benefits': ['+35% tiền thắng', 'Giảm 30% phí', '5 spins free/ngày', 'Bonus hàng tuần']},
        5: {'name': '👑 Kim Cương', 'price': 1000000, 'benefits': ['+50% tiền thắng', 'Giảm 50% phí', '10 spins free/ngày', 'Jackpot ưu tiên']}
    }
    
    text = "👑 *VIP SHOP* 👑\n\n"
    for level, benefits in vip_benefits.items():
        status = "✅" if player[3] >= level else "🔒"
        text += f"{status} {benefits['name']} - {benefits['price']:,} coins\n"
        for b in benefits['benefits']:
            text += f"   └ {b}\n"
        text += "\n"
    
    text += f"💰 VIP Points: {player[4]:,}\n"
    text += "📌 Dùng `/upgrade` để nâng cấp VIP"
    
    await update.message.reply_text(text, parse_mode='Markdown')

async def upgrade_vip(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    player = db.get_player(user_id)
    
    current_vip = player[3]
    next_vip = current_vip + 1
    
    vip_prices = {1:10000, 2:50000, 3:100000, 4:500000, 5:1000000}
    
    if next_vip > 5:
        await update.message.reply_text("👑 Bạn đã đạt VIP cao nhất!")
        return
    
    price = vip_prices[next_vip]
    
    if player[2] < price:
        await update.message.reply_text(f"❌ Cần {price:,} coins để nâng cấp lên VIP {next_vip}")
        return
    
    db.update_balance(user_id, -price)
    db.cursor.execute(
        "UPDATE players SET vip_level = ?, vip_points = vip_points + ? WHERE user_id = ?",
        (next_vip, price, user_id)
    )
    db.conn.commit()
    
    await update.message.reply_text(
        f"🎉 *CHÚC MỪNG!* 🎉\n\n"
        f"Bạn đã nâng cấp lên *VIP {next_vip}*\n"
        f"💰 Đã chi: {price:,} coins\n"
        f"✨ Hưởng ngay các đặc quyền mới!",
        parse_mode='Markdown'
    )

# === MAIN ===
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data
    
    if data.startswith("game_"):
        game = data.replace("game_", "")
        await query.message.reply_text(f"🎮 Đang mở {game}...\nDùng lệnh /{game} để chơi")
    elif data == "leaderboard":
        await leaderboard(update, context)
    elif data == "daily":
        await daily_bonus(update, context)
    elif data == "vip_shop":
        await vip_shop(update, context)
    
    await query.answer()

def main():
    app = Application.builder().token(TOKEN).build()
    
    # Main menu
    app.add_handler(CommandHandler("start", casino_menu))
    app.add_handler(CommandHandler("menu", casino_menu))
    app.add_handler(CommandHandler("help", casino_menu))
    
    # Games
    app.add_handler(CommandHandler("roulette", play_roulette))
    app.add_handler(CommandHandler("slot", play_slot))
    app.add_handler(CommandHandler("baccarat", play_baccarat))
    app.add_handler(CommandHandler("dice", play_dice))
    
    # Features
    app.add_handler(CommandHandler("daily", daily_bonus))
    app.add_handler(CommandHandler("leaderboard", leaderboard))
    app.add_handler(CommandHandler("vip", vip_shop))
    app.add_handler(CommandHandler("upgrade", upgrade_vip))
    app.add_handler(CommandHandler("balance", lambda u,c: u.message.reply_text(f"💰 Balance: {db.get_player(u.effective_user.id)[2]:,} coins")))
    
    # Buttons
    app.add_handler(CallbackQueryHandler(button_handler))
    
    print(f"🎰 CASINO ROYALE {VERSION} STARTED!")
    print(f"📊 {len(GameType)} GAMES AVAILABLE")
    print(f"👑 VIP SYSTEM ACTIVE")
    print(f"💰 JACKPOT READY")
    
    app.run_polling()

if __name__ == "__main__":
    main()
