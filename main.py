import yfinance as yf
import json
import os
import resend
from datetime import datetime
import pytz

def get_prices():
    tickers = {"Crude Oil": "CL=F", "Gold": "GC=F", "Copper": "HG=F"}
    data = {}
    
    for name, symbol in tickers.items():
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period="3d")
            if not hist.empty:
                price = round(hist['Close'].iloc[-1], 2)
                data[name] = price
            else:
                data[name] = "N/A"
        except Exception as e:
            print(f"Error fetching {name}: {e}")
            data[name] = "Error"
    return data

def update_json(new_data):
    filename = 'data.json'
    tz = pytz.timezone('Asia/Shanghai')
    current_time = datetime.now(tz).strftime('%Y-%m-%d %H:%M:%S')
    
    record = {
        "date": current_time,
        "prices": new_data
    }
    
    if os.path.exists(filename):
        with open(filename, 'r', encoding='utf-8') as f:
            try:
                history = json.load(f)
            except json.JSONDecodeError:
                history = []
    else:
        history = []
    
    history.insert(0, record)
    
    history = history[:30]
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(history, f, indent=4, ensure_ascii=False)
        
    return record, history


def find_previous_record(record, history):
    """Return the newest record from before the current record's calendar day."""
    current_date = datetime.strptime(
        record['date'], '%Y-%m-%d %H:%M:%S'
    ).date()
    previous_record = None
    previous_datetime = None

    for candidate in history:
        try:
            candidate_datetime = datetime.strptime(
                candidate['date'], '%Y-%m-%d %H:%M:%S'
            )
        except (KeyError, TypeError, ValueError):
            continue

        if (
            candidate_datetime.date() < current_date
            and (
                previous_datetime is None
                or candidate_datetime > previous_datetime
            )
        ):
            previous_record = candidate
            previous_datetime = candidate_datetime

    return previous_record


def calculate_change(current_price, previous_price):
    """Return the day-over-day percentage change, or None if unavailable."""
    try:
        current = float(current_price)
        previous = float(previous_price)
    except (TypeError, ValueError):
        return None

    if previous == 0:
        return None

    return (current - previous) / previous * 100


def format_price(price):
    """Format numeric prices consistently while preserving error states."""
    if price is None:
        return "N/A"

    try:
        return f"${float(price):,.2f}"
    except (TypeError, ValueError):
        return str(price)


def build_email_html(record, history):
    previous_record = find_previous_record(record, history)
    previous_prices = previous_record.get('prices', {}) if previous_record else {}
    comparison_date = (
        previous_record['date'].split(' ')[0] if previous_record else "N/A"
    )

    items_html = []
    for name, current_price in record['prices'].items():
        previous_price = previous_prices.get(name)
        change = calculate_change(current_price, previous_price)

        if change is None:
            change_icon = "&#8212;"
            change_text = "N/A"
            change_color = "#475569"
            change_background = "#f1f5f9"
        elif change > 0:
            change_icon = "&#8593;"
            change_text = f"+{change:.2f}%"
            change_color = "#047857"
            change_background = "#ecfdf5"
        elif change < 0:
            change_icon = "&#8595;"
            change_text = f"{change:.2f}%"
            change_color = "#b91c1c"
            change_background = "#fef2f2"
        else:
            change_icon = "&#8212;"
            change_text = "0.00%"
            change_color = "#475569"
            change_background = "#f1f5f9"

        items_html.append(f"""
            <tr>
                <td class="content-padding" style="padding: 0 24px 14px; background-color: #ffffff;">
                    <table role="presentation" align="center" width="100%" cellpadding="0" cellspacing="0" border="0" style="width: 100%; margin: 0 auto; border: 1px solid #e2e8f0; border-radius: 16px; background-color: #ffffff; box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);">
                        <tr>
                            <td class="card-cell" width="55%" style="padding: 18px 10px 8px 20px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif; color: #0f172a; font-size: 16px; font-weight: 700; line-height: 1.35;">
                                {name}
                                <br>
                                <span style="color: #94a3b8; font-size: 11px; font-weight: 600; letter-spacing: 0.7px; text-transform: uppercase;">Latest close</span>
                            </td>
                            <td class="card-cell" width="45%" align="right" style="padding: 16px 20px 8px 10px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif; color: #0f172a; line-height: 1.2;">
                                <span class="price-value" style="font-size: 28px; font-weight: 750; letter-spacing: -0.8px;">{format_price(current_price)}</span>
                                <br>
                                <span style="color: #94a3b8; font-size: 11px; font-weight: 600; letter-spacing: 0.7px;">USD</span>
                            </td>
                        </tr>
                        <tr>
                            <td class="card-cell" style="padding: 8px 10px 18px 20px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif; color: #64748b; font-size: 12px; line-height: 1.55;">
                                Previous close
                                <br>
                                <span style="color: #334155; font-size: 14px; font-weight: 600;">{format_price(previous_price)}</span>
                                <br>
                                <span style="color: #94a3b8; font-size: 11px;">{comparison_date}</span>
                            </td>
                            <td class="card-cell" align="right" style="padding: 8px 20px 18px 10px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif; line-height: 1.5;">
                                <span style="display: inline-block; padding: 5px 10px; border-radius: 999px; background-color: {change_background}; color: {change_color}; font-size: 13px; font-weight: 700; white-space: nowrap;">{change_icon}&nbsp;{change_text}</span>
                                <br>
                                <span style="color: #94a3b8; font-size: 11px;">Day over day</span>
                            </td>
                        </tr>
                    </table>
                </td>
            </tr>
        """)

    return f"""
    <!DOCTYPE html>
    <html lang="en" xmlns="http://www.w3.org/1999/xhtml">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <meta name="x-apple-disable-message-reformatting">
        <title>Market Flash</title>
        <style>
            @media only screen and (max-width: 620px) {{
                .outer-padding {{ padding: 16px 8px !important; }}
                .header-padding {{ padding: 26px 20px !important; }}
                .content-padding {{ padding-left: 16px !important; padding-right: 16px !important; }}
                .card-cell {{ padding-left: 16px !important; padding-right: 16px !important; }}
                .headline {{ font-size: 27px !important; }}
                .price-value {{ font-size: 24px !important; }}
            }}
        </style>
    </head>
    <body style="margin: 0; padding: 0; background-color: #eef2f7; -webkit-text-size-adjust: 100%;">
        <div style="display: none; max-height: 0; overflow: hidden; opacity: 0; color: transparent;">
            Your daily commodity prices and day-over-day market movements.
        </div>
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="width: 100%; border-collapse: collapse; background-color: #eef2f7;">
            <tr>
                <td class="outer-padding" align="center" style="padding: 32px 12px;">
                    <table class="email-container" role="presentation" align="center" width="600" cellpadding="0" cellspacing="0" border="0" style="width: 100%; max-width: 600px; margin: 0 auto; border-collapse: separate; border-spacing: 0; border-radius: 20px; overflow: hidden; background-color: #ffffff; box-shadow: 0 16px 40px rgba(15, 23, 42, 0.10);">
                        <tr>
                            <td class="header-padding" style="padding: 30px 32px; background-color: #0f172a; background-image: linear-gradient(135deg, #0f172a 0%, #172554 55%, #1e3a8a 100%);">
                                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                                    <tr>
                                        <td style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;">
                                            <span style="display: inline-block; padding: 6px 10px; border: 1px solid #475569; border-radius: 8px; color: #6ee7b7; font-size: 11px; font-weight: 700; letter-spacing: 1.8px;">MARKET FLASH</span>
                                            <h1 class="headline" style="margin: 18px 0 8px; color: #ffffff; font-size: 31px; font-weight: 750; letter-spacing: -0.8px; line-height: 1.2;">Daily market briefing</h1>
                                            <p style="margin: 0; color: #cbd5e1; font-size: 14px; line-height: 1.6;">Commodity performance, distilled into one quick read.</p>
                                        </td>
                                    </tr>
                                </table>
                            </td>
                        </tr>
                        <tr>
                            <td class="content-padding" style="padding: 26px 24px 22px; background-color: #ffffff;">
                                <p style="margin: 0 0 6px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif; color: #2563eb; font-size: 11px; font-weight: 700; letter-spacing: 1.2px;">COMMODITY SNAPSHOT</p>
                                <h2 style="margin: 0 0 8px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif; color: #0f172a; font-size: 21px; line-height: 1.35;">Your markets, at a glance.</h2>
                                <p style="margin: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif; color: #64748b; font-size: 13px; line-height: 1.6;">Updated {record['date']} &middot; Asia/Shanghai</p>
                            </td>
                        </tr>
                        {''.join(items_html)}
                        <tr>
                            <td class="content-padding" style="padding: 8px 24px 26px; background-color: #ffffff;">
                                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="width: 100%; background-color: #f8fafc; border-radius: 12px;">
                                    <tr>
                                        <td style="padding: 14px 16px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif; color: #64748b; font-size: 12px; line-height: 1.6;">
                                            Day-over-day change is measured against the latest available close before today. Comparison date: <strong style="color: #334155;">{comparison_date}</strong>.
                                        </td>
                                    </tr>
                                </table>
                            </td>
                        </tr>
                        <tr>
                            <td align="center" style="padding: 18px 24px; border-top: 1px solid #e2e8f0; background-color: #f8fafc; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif; color: #94a3b8; font-size: 11px; line-height: 1.6;">
                                Data sourced from yfinance &middot; For informational purposes only
                            </td>
                        </tr>
                    </table>
                </td>
            </tr>
        </table>
    </body>
    </html>
    """


def send_email(record, history):
    api_key = os.environ.get("RESEND_API_KEY")
    to_email = os.environ.get("RECEIVER_EMAIL")
    from_email = os.environ.get("SENDER_EMAIL")
    from_addr = f"Market Report <{from_email}>"

    if not api_key or not to_email:
        print("Error: Missing API keys.")
        return

    resend.api_key = api_key
    html_content = build_email_html(record, history)

    params = {
        "from": from_addr,
        "to": [to_email],
        "subject": f"📈 Quotation Update - {record['date'].split(' ')[0]}",
        "html": html_content
    }

    try:
        resend.Emails.send(params)
        print("Email sent successfully!")
    except Exception as e:
        print("Error sending email:", e)

if __name__ == "__main__":
    print("Starting job...")
    prices = get_prices()
    print(f"Fetched prices: {prices}")
    
    if prices:
        current_record, history = update_json(prices)
        send_email(current_record, history)
        print("Job finished.")
    else:
        print("Failed to fetch prices.")
