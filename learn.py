#!/usr/bin/env python3
"""
Language Learner - 语言学习助手
支持：词汇记忆、复习提醒、进度追踪、飞书发送
"""

import os
import json
import requests
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

# 配置
CONFIG_PATH = Path.home() / ".openclaw" / "openclaw.json"
SECRET_PATH = Path.home() / ".openclaw" / "secrets" / "feishu_app_secret"
RECEIVER_ID = "ou_a44cdd1c2064d3c9c22242b61ff8b926"


def load_config():
    default = {
        "vocab_file": "vocabulary.json",
        "learning_languages": ["英语", "日语", "韩语", "法语", "德语"],
        "default_language": "英语",
        "daily_words_count": 5,
        "review_days": [1, 3, 7, 14, 30]  # 记忆曲线天数
    }
    if Path("config.json").exists():
        with open("config.json") as f:
            default.update(json.load(f))
    return default


def load_openclaw_config():
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH) as f:
            return json.load(f)
    return {}


def load_secret():
    if SECRET_PATH.exists():
        with open(SECRET_PATH) as f:
            return f.read().strip()
    return None


class LanguageLearner:
    """语言学习助手"""
    
    def __init__(self, vocab_file: str = "vocabulary.json"):
        self.config = load_config()
        self.vocab_file = self.config.get("vocab_file", "vocabulary.json")
        self.vocabulary = self.load_vocabulary()
    
    def load_vocabulary(self) -> Dict:
        """加载词汇库"""
        if os.path.exists(self.vocab_file):
            with open(self.vocab_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    def save_vocabulary(self):
        """保存词汇库"""
        with open(self.vocab_file, 'w', encoding='utf-8') as f:
            json.dump(self.vocabulary, f, ensure_ascii=False, indent=2)
    
    def add_word(self, word: str, meaning: str, sentence: str = "",
                 language: str = None, level: str = "CET4") -> Dict:
        """添加词汇"""
        language = language or self.config.get("default_language", "英语")
        
        if language not in self.vocabulary:
            self.vocabulary[language] = []
        
        word_id = len(self.vocabulary[language]) + 1
        
        word_entry = {
            "id": word_id,
            "word": word,
            "meaning": meaning,
            "sentence": sentence,
            "level": level,
            "created_at": datetime.now().isoformat(),
            "review_count": 0,
            "mastered": False,
            "mastered_at": None,
            "last_reviewed": None,
            "next_review": None,
            "reviews": []  # 复习记录
        }
        
        self.vocabulary[language].append(word_entry)
        self.save_vocabulary()
        
        return word_entry
    
    def review_word(self, word_id: int, language: str = None, correct: bool = True) -> bool:
        """复习词汇"""
        language = language or self.config.get("default_language", "英语")
        
        if language not in self.vocabulary:
            return False
        
        for word in self.vocabulary[language]:
            if word.get("id") == word_id:
                word["review_count"] = word.get("review_count", 0) + 1
                word["last_reviewed"] = datetime.now().isoformat()
                
                # 更新复习记录
                if "reviews" not in word:
                    word["reviews"] = []
                word["reviews"].append({
                    "date": datetime.now().isoformat(),
                    "correct": correct
                })
                
                # 计算下次复习时间
                review_days = self.config.get("review_days", [1, 3, 7, 14, 30])
                review_count = word.get("review_count", 0)
                
                if correct:
                    day_index = min(review_count, len(review_days) - 1)
                    next_days = review_days[day_index]
                else:
                    next_days = 1  # 答错明天继续
                
                word["next_review"] = (datetime.now() + timedelta(days=next_days)).strftime("%Y-%m-%d")
                
                # 判断是否掌握（复习5次以上且连续正确）
                if word["review_count"] >= 5 and correct:
                    word["mastered"] = True
                    word["mastered_at"] = datetime.now().isoformat()
                
                self.save_vocabulary()
                return True
        
        return False
    
    def get_words_for_review(self, language: str = None) -> List[Dict]:
        """获取待复习词汇"""
        language = language or self.config.get("default_language", "英语")
        today = datetime.now().strftime("%Y-%m-%d")
        
        if language not in self.vocabulary:
            return []
        
        # 筛选今天需要复习的
        to_review = []
        for word in self.vocabulary[language]:
            # 新词（从未复习）
            if not word.get("last_reviewed"):
                to_review.append(word)
            # 复习日到期的
            elif word.get("next_review") and word.get("next_review") <= today:
                if not word.get("mastered"):
                    to_review.append(word)
        
        return to_review
    
    def get_new_words(self, language: str = None, count: int = None) -> List[Dict]:
        """获取新词汇"""
        language = language or self.config.get("default_language", "英语")
        
        if language not in self.vocabulary:
            return []
        
        new_words = [w for w in self.vocabulary[language] if not w.get("last_reviewed")]
        count = count or self.config.get("daily_words_count", 5)
        
        return new_words[:count]
    
    def get_mastered_words(self, language: str = None) -> List[Dict]:
        """获取已掌握词汇"""
        language = language or self.config.get("default_language", "英语")
        
        if language not in self.vocabulary:
            return []
        
        return [w for w in self.vocabulary[language] if w.get("mastered")]
    
    def get_stats(self, language: str = None) -> Dict:
        """获取统计"""
        language = language or self.config.get("default_language", "英语")
        
        if language not in self.vocabulary:
            return {"total": 0, "mastered": 0, "learning": 0}
        
        words = self.vocabulary[language]
        mastered = [w for w in words if w.get("mastered")]
        learning = [w for w in words if not w.get("mastered")]
        
        return {
            "total": len(words),
            "mastered": len(mastered),
            "learning": len(learning),
            "mastered_rate": len(mastered) / len(words) * 100 if words else 0
        }
    
    def format_word(self, word: Dict, show_answer: bool = False, index: int = None) -> str:
        """格式化词汇"""
        level_emojis = {
            "CET4": "🔰",
            "CET6": "📚",
            "TOEFL": "🎓",
            "IELTS": "🎓",
            "GRE": "🧠",
            "专八": "🏆"
        }
        
        emoji = level_emojis.get(word.get("level", ""), "📖")
        
        lines = []
        if index:
            lines.append(f"{emoji} **{index}. {word['word']}**")
        else:
            lines.append(f"{emoji} **{word['word']}**")
        
        lines.append(f"   释义: {word.get('meaning', '')}")
        
        if word.get("sentence"):
            lines.append(f"   例句: {word['sentence']}")
        
        # 复习信息
        review_count = word.get("review_count", 0)
        mastered = word.get("mastered", False)
        
        if mastered:
            lines.append(f"   ✅ 已掌握 (复习 {review_count} 次)")
        elif review_count > 0:
            next_review = word.get("next_review", "")
            lines.append(f"   🔄 复习 {review_count} 次 | 下次: {next_review}")
        else:
            lines.append(f"   🆕 新词")
        
        return "\n".join(lines)
    
    def format_daily_review(self, language: str = None) -> str:
        """格式化每日复习"""
        language = language or self.config.get("default_language", "英语")
        today = datetime.now().strftime("%Y-%m-%d")
        weekday = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][datetime.now().weekday()]
        
        stats = self.get_stats(language)
        to_review = self.get_words_for_review(language)
        new_words = self.get_new_words(language, count=3)
        
        message = [
            f"📚 **每日语言学习** - {today} ({weekday})\n",
            f"{'='*45}\n",
            "",
            f"📊 **学习进度 ({language}):**",
            f"   📖 总词汇: {stats['total']}",
            f"   ✅ 已掌握: {stats['mastered']} ({stats['mastered_rate']:.0f}%)",
            f"   🔄 学习中: {stats['learning']}",
            "",
            f"🔔 **今日任务 ({len(to_review) + len(new_words)} 项):**\n"
        ]
        
        # 复习词汇
        if to_review:
            message.append(f"🔄 **需要复习 ({len(to_review)} 项):**\n")
            for i, word in enumerate(to_review[:5], 1):
                message.append(self.format_word(word, index=i))
                message.append("")
        
        # 新词
        if new_words:
            message.append(f"🆕 **今日新词 ({len(new_words)} 项):**\n")
            for i, word in enumerate(new_words, 1):
                message.append(self.format_word(word, index=i))
                message.append("")
        
        if not to_review and not new_words:
            message.append("   🎉 今日任务完成！\n")
        
        # 快捷操作
        message.append(f"{'='*45}\n")
        message.append(f"💡 **快捷操作:**")
        message.append(f"   添加: python3 learn.py add \"单词\" \"释义\" [例句] [等级]")
        message.append(f"   复习: python3 learn.py review [ID] [对/错]")
        message.append(f"   列表: python3 learn.py list [新词/复习/掌握]")
        message.append(f"   发送: python3 learn.py send")
        message.append("")
        message.append(f"#学习 #词汇 #语言")
        
        return "\n".join(message)
    
    def format_word_list(self, language: str = None, category: str = "all") -> str:
        """格式化词汇列表"""
        language = language or self.config.get("default_language", "英语")
        
        if language not in self.vocabulary:
            return f"❌ {language} 暂无词汇"
        
        words = self.vocabulary[language]
        
        if category == "mastered":
            words = [w for w in words if w.get("mastered")]
            title = f"✅ 已掌握 ({len(words)})"
        elif category == "learning":
            words = [w for w in words if not w.get("mastered")]
            title = f"🔄 学习中 ({len(words)})"
        else:
            title = f"📖 全部词汇 ({len(words)})"
        
        message = [f"📚 **{language} 词汇列表** - {title}\n"]
        
        # 按掌握状态分组
        mastered = [w for w in words if w.get("mastered")]
        learning = [w for w in words if not w.get("mastered")]
        
        if mastered:
            message.append(f"✅ **已掌握 ({len(mastered)}):**")
            for word in mastered[:10]:
                message.append(f"   ✓ {word['word']} - {word.get('meaning', '')[:20]}")
            
            if len(mastered) > 10:
                message.append(f"   ... 还有 {len(mastered) - 10} 个")
            message.append("")
        
        if learning:
            message.append(f"🔄 **学习中 ({len(learning)}):**")
            for word in learning[:10]:
                message.append(f"   • {word['word']} - {word.get('meaning', '')[:20]}")
            
            if len(learning) > 10:
                message.append(f"   ... 还有 {len(learning) - 10} 个")
        
        message.append(f"\n💡 使用 python3 learn.py review [ID] [对/错] 复习词汇")
        
        return "\n".join(message)


def get_tenant_access_token(app_id, app_secret):
    url = "https://open.larksuite.com/open-apis/auth/v3/tenant_access_token/internal"
    resp = requests.post(url, json={"app_id": app_id, "app_secret": app_secret})
    result = resp.json()
    return result.get("tenant_access_token") if result.get("code") == 0 else None


def send_to_feishu(token, receiver_id, content):
    url = "https://open.larksuite.com/open-apis/im/v1/messages"
    params = {"receive_id_type": "open_id"}
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    data = {
        "receive_id": receiver_id,
        "msg_type": "text",
        "content": json.dumps({"text": content})
    }
    resp = requests.post(url, params=params, headers=headers, json=data)
    return resp.json().get("code") == 0


def main():
    import sys
    
    learner = LanguageLearner()
    
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        
        # 添加词汇
        if cmd == "add" and len(sys.argv) > 3:
            word = sys.argv[2]
            meaning = sys.argv[3]
            sentence = sys.argv[4] if len(sys.argv) > 4 else ""
            level = sys.argv[5] if len(sys.argv) > 5 else "CET4"
            language = sys.argv[6] if len(sys.argv) > 6 else None
            
            result = learner.add_word(word, meaning, sentence, language, level)
            print(f"\n✅ 已添加: {word}")
            print(f"   释义: {meaning}")
            return
        
        # 复习
        elif cmd == "review" and len(sys.argv) > 3:
            try:
                word_id = int(sys.argv[2])
                correct_str = sys.argv[3].lower()
                correct = correct_str in ["对", "correct", "y", "1", "true"]
                language = sys.argv[4] if len(sys.argv) > 4 else None
                
                if learner.review_word(word_id, language, correct):
                    print(f"\n✅ 复习完成")
                    print(f"   ID: {word_id}")
                    print(f"   结果: {'正确' if correct else '需要再记'}")
                else:
                    print(f"\n❌ 未找到该词汇")
            except:
                print(f"\n❌ 用法: review [ID] [对/错] [语言]")
            return
        
        # 列表
        elif cmd == "list" and len(sys.argv) > 2:
            category = sys.argv[2] if sys.argv[2] in ["new", "review", "mastered"] else "all"
            language = sys.argv[3] if len(sys.argv) > 3 else None
            print(f"\n{learner.format_word_list(language, category)}")
            return
        
        # 发送到飞书
        elif cmd == "send":
            content = learner.format_daily_review()
            
            app_config = load_openclaw_config()
            app_id = app_config.get("channels", {}).get("feishu", {}).get("appId")
            app_secret = load_secret()
            
            if app_id and app_secret:
                token = get_tenant_access_token(app_id, app_secret)
                if token:
                    if send_to_feishu(token, RECEIVER_ID, content):
                        print("\n✅ 已发送至飞书！")
                        return
            print("\n❌ 发送失败或未配置")
            return
    
    # 默认每日复习
    print(f"\n{'='*50}")
    print(f"📚 语言学习 - {datetime.now().strftime('%Y-%m-%d')}")
    print(f"{'='*50}\n")
    print(learner.format_daily_review())


if __name__ == "__main__":
    main()
