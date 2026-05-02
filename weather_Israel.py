import asyncio
from mcp.server.fastmcp import FastMCP
from playwright.async_api import TimeoutError as PlaywrightTimeout
from playwright.async_api import async_playwright, Page, Browser, Playwright

mcp = FastMCP("weather-Israel")

FORECAST_URL = "https://www.weather2day.co.il/forecast"

# משתנים גלובליים לשמירת מצב הדפדפן בין קריאות של ה-LLM
browser_state = {
    "playwright": None,
    "browser": None,
    "page": None
}

@mcp.tool()
async def open_weather_forecast_israel() -> str:
    """פותח את הדפדפן ומנווט לדף של אתר מזג האוויר הישראלי"""
    
    # סגירת דפדפן קודם אם נשאר פתוח מפעולה קודמת
    if browser_state["browser"]:
        await browser_state["browser"].close()
        
    p = await async_playwright().start()
    
    # בשלב הפיתוח: headless=False כדי לראות את הפעולות בעיניים
    browser = await p.chromium.launch(headless=False) 
    page = await browser.new_page()
    
    browser_state["playwright"] = p
    browser_state["browser"] = browser
    browser_state["page"] = page
    
    # ניווט ל-URL המוגדר למעלה
    await page.goto(FORECAST_URL)
    
    return "הדפדפן נפתח בהצלחה ואנחנו נמצאים באתר. אפשר כעת להזין את שם העיר."

@mcp.tool()
async def enter_weather_forecast_city_israel(city: str) -> str:
    """מקבל שם עיר ומזין אותה בשדה המתאים בדף"""
    
    page: Page = browser_state.get("page")
    if not page:
        return "שגיאה: הדפדפן לא פתוח. יש לקרוא קודם לפונקציה open_weather_forecast_israel."
        
    search_input = page.locator("input[type='text']").first
    
    await search_input.click()
    await search_input.fill(city)
    
    # המתנה קצרה כדי לאפשר לרשימת הערים להיפתח
    await page.wait_for_timeout(1000) 
    
    return f"העיר '{city}' הוזנה בהצלחה בתיבת החיפוש. כעת יש לבחור את העיר מהרשימה."

@mcp.tool()
async def select_weather_forecast_city_israel() -> str:
    """בוחר את הפריט הראשון ברשימת הערים שנפתחה"""
    
    page: Page = browser_state.get("page")
    if not page:
        return "שגיאה: הדפדפן לא פתוח. יש להתחיל את התהליך מהתחלה."
        
    # בחירת התוצאה הראשונה מהרשימה ולחיצה על אנטר
    await page.keyboard.press("ArrowDown")
    await page.keyboard.press("Enter")
    
    # המתנה לטעינת הדף, עם בלוק try-except לטיפול ב-Timeout
    try:
        await page.wait_for_load_state("networkidle", timeout=5000)
    except PlaywrightTimeout:
        # במידה ויש עיכוב בטעינה של סקריפטים מסוימים, פשוט נמשיך הלאה
        pass 
        
    return "הדף של העיר נטען בהצלחה! כעת יש להשתמש בכלי extract_weather_info_israel כדי לקרוא את התחזית."

@mcp.tool()
async def extract_weather_info_israel() -> str:
    """מחלץ את נתוני התחזית מתוך הדף הנוכחי, מנקה את הטקסט ומחזיר אותו"""
    
    page: Page = browser_state.get("page")
    if not page:
        return "שגיאה: אין דף פעיל לקרוא ממנו. אנא נווט קודם לעיר הרצויה."
        
    # שליפת כל הטקסט הגולמי מהדף
    raw_text = await page.evaluate("document.body.innerText")
    
    # --- תהליך הניקוי (RAG) ---
    # נפרק את הטקסט לשורות
    lines = raw_text.split('\n')
    
    # נסנן החוצה שורות ריקות ונוריד רווחים מיותרים מכל צד
    clean_lines = [line.strip() for line in lines if line.strip()]
    
    # נחבר את השורות חזרה לטקסט אחד מסודר
    clean_text = "\n".join(clean_lines)
    
    # נחזיר למודל טקסט נקי (אפשר להחזיר רק את ה-2000 תווים הראשונים כדי לא להעמיס)
    return f"הנה המידע המזוקק מהאתר:\n{clean_text[:2000]}"


def main():
    # הרצת שרת ה-MCP באמצעות ממשק stdio
    mcp.run(transport="stdio")

if __name__ == "__main__":
    main()