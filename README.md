# MCP Weather Agent

פרויקט זה הוא סוכן מזג אוויר מבוסס על Model Context Protocol (MCP), המאפשר לקבל מידע על מזג האוויר בישראל ובארצות הברית באמצעות גלישה אוטומטית באתרים רלוונטיים.

## מטרת הפרויקט

הסוכן משתמש ב-Google Generative AI ובכלי MCP כדי לספק תשובות על מזג האוויר. הוא כולל שני שרתי MCP נפרדים:
- שרת למזג אוויר בישראל (weather_Israel.py)
- שרת למזג אוויר בארצות הברית (weather_USA.py)

כל שרת משתמש ב-Playwright לגלישה אוטומטית באתרי מזג אוויר מקומיים.

## דרישות מערכת

- Python 3.13+
- מפתח API של Google Generative AI
- חיבור אינטרנט

## התקנה

1. התקן את התלויות:
   ```bash
   pip install -r requirements.txt
   ```

2. צור קובץ `.env` והוסף את מפתח ה-API שלך:
   ```
   GOOGLE_API_KEY=your_api_key_here
   ```

## איך להריץ

1. הרץ את השרת הראשי:
   ```bash
   python host.py
   ```

השרת יתחבר לשרתי MCP של מזג האוויר ויאפשר שאילתות דרך Google Generative AI.

## דוגמאות לשאלות

הסוכן יכול לענות על שאלות כמו:

### מזג אוויר בישראל:
- "מה מזג האוויר בתל אביב היום?"
- "תן לי תחזית לירושלים לשבוע הקרוב"
- "כמה מעלות בנתניה עכשיו?"

### מזג אוויר בארצות הברית:
- "What's the weather in New York today?"
- "Give me the forecast for Los Angeles"
- "How's the weather in Chicago right now?"

הסוכן יפתח דפדפן אוטומטי, ינווט לאתר המתאים, יזין את שם העיר ויחלץ את המידע הנדרש.

## מבנה הפרויקט

- `host.py`: השרת הראשי שמתחבר ל-Google Generative AI ולשרתי MCP
- `client.py`: לקוח MCP בסיסי
- `weather_Israel.py`: שרת MCP למזג אוויר ישראלי
- `weather_USA.py`: שרת MCP למזג אוויר אמריקאי
- `pyproject.toml`: הגדרות הפרויקט והתלויות

## הערות

- הפרויקט משתמש בגלישה ללא אימות SSL לצורכי פיתוח
- הדפדפן פועל במצב לא-ראשי (headless=False) כדי לאפשר צפייה בפעולות