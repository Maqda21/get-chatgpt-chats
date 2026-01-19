import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import time
import os

# === SETTINGS ===
SAVE_DIR = "chatgpt_chats"
MAX_CHATS = 1000
CHROME_VERSION = 138

# === SETUP BROWSER ===
options = uc.ChromeOptions()
options.add_argument("--start-maximized")
driver = uc.Chrome(options=options, version_main=CHROME_VERSION)

# === OPEN CHATGPT ===
driver.get("https://chat.openai.com/chat")
print("Please log in manually, then press Enter here once you're on the chats page.")
input("Waiting for manual login...")

# === ENSURE SAVE FOLDER EXISTS ===
os.makedirs(SAVE_DIR, exist_ok=True)

# === HELPER: Get only real chat links (not nav) ===
def get_chat_links():
    all_links = driver.find_elements(By.XPATH, "//nav//a")
    chat_links = []
    for link in all_links:
        href = link.get_attribute("href")
        if href and "/c/" in href:
            chat_links.append(link)
    return chat_links

# === SCROLL TO LOAD ALL CHATS ===
def scroll_sidebar_to_load_all_chats():
    sidebar = driver.find_element(By.XPATH, "//nav")
    last_count = -1

    for step in range(100):
        driver.execute_script("arguments[0].scrollTop += 200", sidebar)
        time.sleep(0.5)

        chat_links = get_chat_links()
        current_count = len(chat_links)

        print(f"Step {step+1}: {current_count} chats loaded")

        if current_count == last_count:
            print("📭 No new chats loaded. Stopping scroll.")
            break
        last_count = current_count

    print(f"✅ Finished scrolling. Total chats loaded: {last_count}")

scroll_sidebar_to_load_all_chats()

# === LOOP OVER CHATS ===
for i in range(MAX_CHATS):
    try:
        chat_links = get_chat_links()

        if i >= len(chat_links):
            print("📭 Reached end of available chats.")
            break

        chat = chat_links[i]

        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", chat)
        time.sleep(0.5)

        # Hide sticky footer
        driver.execute_script("""
            let footer = document.querySelector('div.sticky.bottom-0');
            if (footer) footer.style.display = 'none';
        """)

        WebDriverWait(driver, 10).until(EC.element_to_be_clickable(chat))
        chat.click()

        # Wait until main chat container loads
        try:
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.XPATH, "//main"))
            )
        except TimeoutException:
            print(f"⚠️ Chat {i+1} did not load main container. Skipping.")
            continue

        time.sleep(1)

        # === Extract user + assistant messages ===
        container = driver.find_element(By.XPATH, "//main")
        blocks = container.find_elements(By.XPATH, ".//div[contains(@class, 'group')]")

        message_chunks = []
        for block in blocks:
            role = "Assistant"

            # Detect role based on name tag
            try:
                role_label = block.find_element(By.CSS_SELECTOR, "div > div.flex.items-center.gap-3 > div.font-semibold")
                label_text = role_label.text.strip().lower()
                if "you" in label_text or "ty" in label_text:
                    role = "User"
            except:
                pass  # Default to Assistant

            texts = block.find_elements(By.CSS_SELECTOR, "div.markdown.prose")
            if texts:
                msg = "\n".join([t.text.strip() for t in texts if t.text.strip()])
                message_chunks.append(f"{role}:\n{msg}")
                continue

            images = block.find_elements(By.TAG_NAME, "img")
            if images:
                message_chunks.append(f"{role}:\n[IMAGE]")
                continue

            message_chunks.append(f"{role}:\n[UNKNOWN CONTENT]")

        chat_text = "\n\n".join(message_chunks)

        if not chat_text.strip():
            print(f"⚠️ Chat {i+1} is completely empty. Skipping.")
            continue

        filename = os.path.join(SAVE_DIR, f"chat_{i+1:03}.txt")
        with open(filename, "w", encoding="utf-8") as f:
            f.write(chat_text)

        print(f"✅ Saved chat {i+1} to {filename}")
        time.sleep(2)

    except Exception as e:
        print(f"❌ Error on chat {i+1}: {e}")
        continue

# === CLEAN EXIT ===
try:
    driver.quit()
except:
    pass

del driver
print("🎉 Done saving chats.")
