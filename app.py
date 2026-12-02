import os
import threading
from flask import Flask
from mister_novostnik import main as bot_main

app = Flask(__name__)

@app.route('/')
def health_check():
    return "Bot is running", 200

def run_bot():
    bot_main()

if __name__ == "__main__":
    # Запускаем бота в отдельном потоке
    bot_thread = threading.Thread(target=run_bot)
    bot_thread.daemon = True
    bot_thread.start()
    
    # Запускаем веб-сервер для Render
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)