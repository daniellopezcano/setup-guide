This guide explains how to send emails using Python. The steps and examples are based on information from [this video](https://www.youtube.com/watch?v=g_j6ILT-X0k&ab_channel=ThePyCoach).
##### **Generate an App Password**
1. Log in to your Gmail account.
2. Go to **Google Account Settings** > **Security**.
3. Enable **2-Step Verification** (if not already enabled).
4. Under **App Passwords**, generate a new password:
    - Select **Mail** as the app.
    - Select your device type.
5. Copy the generated password (e.g., `abcd efgh ijkl mnop`).
##### **Write and Test the Python Code**
Use the following Python code to send a test email:
```python
import os
from email.message import EmailMessage
import smtplib
import ssl

# Email configuration
EMAIL_SENDER = "your.email@gmail.com"
EMAIL_PASSWORD = os.environ["EMAIL_PASSWORD"]  # never write the password in the file
EMAIL_RECEIVER = "your.email@gmail.com"

# Email content
subject = "Test Email"
body = """
This is a test email sent from Python.
If you're reading this, the email setup works correctly!
"""

# Create email message
em = EmailMessage()
em["From"] = EMAIL_SENDER
em["To"] = EMAIL_RECEIVER
em["Subject"] = subject
em.set_content(body)

# Send email
try:
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as smtp:
        smtp.login(EMAIL_SENDER, EMAIL_PASSWORD)
        smtp.sendmail(EMAIL_SENDER, EMAIL_RECEIVER, em.as_string())
        print("Test email sent successfully!")
except Exception as e:
    print(f"Failed to send email: {e}")

```
##### **Testing the Script**
1. Save the code in a file, e.g., `test_send_email.py`.
2. Load the app password into an environment variable (typed without being shown or saved in the shell history) and run the script:
```bash
    read -rs EMAIL_PASSWORD && export EMAIL_PASSWORD
    python test_send_email.py
```
3. Check your inbox. You should receive an email with the subject "Test Email".
##### **If the login fails**
Errors such as `Username and Password not accepted` or `Connection unexpectedly closed` when logging in often mean that the app password is no longer valid. Google revokes all of them when you change the password of the account. Create a new one.
##### **Automatic scripts**
A script run by cron does not see the variables of your terminal. Save the app password in a file that only you can read, outside any git repository, and read it from the script. [[System monitoring]] does this.
