"""
Idempotent seed script to populate starter multiple-choice quiz questions.
"""
from app.db import get_db_connection

STARTER_QUESTIONS = [
    # 1. Email Phishing (5 questions)
    (
        "spotting-email-phishing-red-flags",
        "You receive an email claiming to be from your bank with the sender 'support@paypa1-security.com'. What is the most reliable red flag?",
        "The email address contains lookalike characters substituting letters with numbers",
        "The email was received on a weekday",
        "The email contains the bank's public logo",
        "The email has an unsubscribe link",
        "A",
        "Attackers frequently register typo-squatted lookalike domains (e.g. paypa1 instead of paypal) to fool rushed readers."
    ),
    (
        "spotting-email-phishing-red-flags",
        "What should you do before clicking on any hyperlink in an unexpected email?",
        "Click it immediately to see if it asks for a password",
        "Forward it to all your friends to ask their opinion",
        "Hover your cursor over the link to verify the true destination URL in the status bar",
        "Reply to the sender asking if they really sent it",
        "C",
        "Hovering over links reveals the real destination URL, which often points to a completely different, malicious domain."
    ),
    (
        "spotting-email-phishing-red-flags",
        "An email threatens: 'Your account will be permanently suspended within 2 hours unless you verify now.' What tactic is this?",
        "Routine system maintenance",
        "Artificial urgency designed to trigger panic and bypass verification",
        "Standard customer loyalty outreach",
        "Two-factor authentication enrollment",
        "B",
        "Phishers create artificial deadlines so targets act quickly without inspecting the sender or destination domain."
    ),
    (
        "spotting-email-phishing-red-flags",
        "Which unexpected email attachment format carries the highest risk of executing malware or phishing scripts?",
        "Plain .txt release notes from a known internal repo",
        "A .html, .zip, or macro-enabled .docm file from an unknown sender",
        "A standard JPEG photo shared in a verified thread",
        "A calendar invite from your scheduled meeting",
        "B",
        "HTML smuggling files, password-protected ZIPs, and macro-enabled Office documents are common malware and credential-harvesting vectors."
    ),
    (
        "spotting-email-phishing-red-flags",
        "You receive a suspicious password-reset email from your email provider. What is the safest way to check your account?",
        "Click the 'Cancel Reset' button inside the email",
        "Reply with your current password so support can secure it",
        "Open a new browser tab, manually type the official website address, and check your security alerts",
        "Download the attached PDF form to verify your identity",
        "C",
        "Always navigate directly via a bookmark or typed official URL instead of trusting links inside unexpected emails."
    ),

    # 2. Banking & UPI Fraud (5 questions)
    (
        "banking-upi-kyc-fraud-defense",
        "A caller claims you have won a cash reward on a marketplace and asks you to enter your UPI PIN to 'receive the refund'. What happens if you enter your PIN?",
        "Money will be deposited directly into your bank account",
        "Money will be debited and transferred OUT of your bank account to the scammer",
        "Your bank account will be upgraded to premium",
        "Nothing happens because PINs only verify incoming payments",
        "B",
        "A UPI PIN is strictly used to AUTHORIZE outgoing payments. Entering your UPI PIN will transfer your own money away."
    ),
    (
        "banking-upi-kyc-fraud-defense",
        "An SMS claims your bank KYC expired and asks you to install 'AnyDesk' or 'QuickSupport' for remote verification. What should you do?",
        "Install the app immediately so your bank account is not frozen",
        "Refuse to install screen-sharing software and contact your bank through official numbers only",
        "Share the remote connection code with the caller",
        "Provide your debit card CVV over the phone",
        "B",
        "Banks will NEVER ask you to install remote screen-sharing tools. Attackers use them to monitor your screen and read your OTPs."
    ),
    (
        "banking-upi-kyc-fraud-defense",
        "When do you need to enter an OTP or UPI PIN on a legitimate banking transaction?",
        "Whenever someone sends money TO your account",
        "Only when YOU are authorizing a debit, payment, or sensitive account change",
        "To claim a cashback prize from a stranger",
        "To unblock an incoming bank transfer",
        "B",
        "Receiving funds never requires entering a PIN or sharing an OTP. Those credentials strictly authorize outgoing money or access."
    ),
    (
        "banking-upi-kyc-fraud-defense",
        "You receive a UPI 'Collect Request' notification from an unknown buyer claiming it will credit Rs. 5,000 to your account. What will approving it do?",
        "Credit Rs. 5,000 into your bank balance",
        "Debit Rs. 5,000 from your bank account and send it to the requester",
        "Verify your UPI ID without moving funds",
        "Lock the buyer's account automatically",
        "B",
        "A UPI Collect Request is a payment request asking you to PAY the sender. Approving it with your PIN sends money out."
    ),
    (
        "banking-upi-kyc-fraud-defense",
        "If you accidentally shared an OTP or authorized a fraudulent banking transaction, what should you do first?",
        "Wait 48 hours to see if the transaction reverses on its own",
        "Call your bank's official fraud helpline immediately to freeze accounts/cards and report the cybercrime",
        "Post your bank account number on social media asking for help",
        "Install another remote support app from a search ad",
        "B",
        "Immediate escalation to your bank's official helpline and national cybercrime reporting maximizes the chance of freezing stolen funds."
    ),

    # 3. SMS Smishing (5 questions)
    (
        "sms-smishing-fake-alerts",
        "You receive an SMS stating: 'Electricity will be disconnected at 9 PM tonight unless you pay immediately via bit.ly/power-pay'. What is the primary psychological technique used here?",
        "Humor and entertainment",
        "Artificial urgency and fear",
        "Scientific authority",
        "Curiosity about electricity generation",
        "B",
        "Scammers deliberately set imminent deadlines (like 'tonight at 9 PM') so victims panic and pay before verifying with their utility provider."
    ),
    (
        "sms-smishing-fake-alerts",
        "Why do smishing attackers frequently use shortened URLs like bit.ly or tinyurl in text messages?",
        "To make the webpage load faster on 5G networks",
        "To hide the true malicious destination domain from the recipient",
        "To automatically encrypt your SMS inbox",
        "Because telecom carriers block official bank domains",
        "B",
        "Shortened links conceal the real domain name so victims cannot tell they are visiting a phishing site."
    ),
    (
        "sms-smishing-fake-alerts",
        "You get an SMS from a personal 10-digit mobile number claiming you won a smartphone giveaway and asking for a Rs. 99 shipping fee. What is the safest response?",
        "Pay the Rs. 99 fee using your debit card",
        "Reply with your home address and date of birth",
        "Ignore, block, and report the SMS as spam without clicking the link",
        "Forward the link to family members so they can claim prizes too",
        "C",
        "Unsolicited prize texts from random mobile numbers demanding small 'verification' or 'shipping' fees are classic smishing scams."
    ),
    (
        "sms-smishing-fake-alerts",
        "How should you verify an SMS claiming your bank card or tax refund needs immediate action?",
        "Tap the link inside the SMS and log in quickly",
        "Call the phone number written inside the suspicious SMS",
        "Open the official app directly or visit the official website typed manually",
        "Reply 'VERIFY' with your card expiry date",
        "C",
        "Never trust links or callback numbers inside an unsolicited SMS; always verify through official apps or known portals."
    ),
    (
        "sms-smishing-fake-alerts",
        "Which clue strongly indicates a text message is smishing rather than a legitimate alert?",
        "It comes with an unfamiliar lookalike domain like 'sbi-kyc-update-alert.xyz'",
        "It tells you to check your official app without any links",
        "It uses your official masked account format and asks for no sensitive data",
        "It reminds you not to share your OTP with anyone",
        "A",
        "Lookalike domains on unusual TLDs (.xyz, .top, .info) pretending to be banks or utilities are strong indicators of smishing."
    ),

    # 4. QR Code (Quishing) Fraud (5 questions)
    (
        "qr-code-quishing-scam-awareness",
        "A buyer on an online marketplace insists on sending you a QR code to scan on your phone so they can 'pay you'. How should you handle this?",
        "Scan it and enter your PIN right away",
        "Never scan a QR code to receive money; receiving payments only requires sharing your UPI ID or phone number",
        "Ask them to send the QR code via SMS instead",
        "Print the QR code first",
        "B",
        "Scanning a QR code on UPI is exclusively for PAYING someone. You never scan a code to receive money."
    ),
    (
        "qr-code-quishing-scam-awareness",
        "Why do cybercriminals send QR codes inside phishing emails instead of regular clickable hyperlinks?",
        "QR codes load higher-resolution company logos",
        "Email security filters cannot easily inspect URLs embedded inside images, forcing users onto less-protected mobile phones",
        "QR codes automatically verify HTTPS certificates",
        "QR codes cannot open phishing websites",
        "B",
        "Putting malicious URLs inside QR images evades text-based email link scanners and moves the user to their personal mobile device."
    ),
    (
        "qr-code-quishing-scam-awareness",
        "When scanning a payment QR code at a physical shop or parking meter, what should you check first?",
        "Whether the QR sticker looks tampered with or pasted over another code, and verify the payee name shown in your payment app",
        "Whether the QR code is printed in black and white",
        "Only the amount field after entering your PIN",
        "Nothing, all physical QR codes are verified by the camera",
        "A",
        "Fraudsters paste fake QR stickers over merchant standees and parking meters; always inspect the sticker and confirm the registered payee name."
    ),
    (
        "qr-code-quishing-scam-awareness",
        "After scanning an unexpected QR code from a flyer, your phone browser opens a page asking for your Microsoft or Google login. What should you do?",
        "Sign in immediately to view the document",
        "Close the page immediately without entering any credentials",
        "Enter an old password just to test it",
        "Turn off Wi-Fi and submit the form anyway",
        "B",
        "Unexpected QR codes leading to login prompts are classic 'quishing' credential-harvesting attacks."
    ),
    (
        "qr-code-quishing-scam-awareness",
        "What built-in smartphone habit helps reduce the risk of malicious QR links?",
        "Enabling auto-open URLs without previewing them",
        "Previewing the decoded URL shown by your camera app and checking the domain before tapping to open",
        "Sharing every scanned QR link with contacts",
        "Disabling screen lock on your phone",
        "B",
        "Always inspect the domain previewed by your QR scanner before opening the link in a browser."
    ),

    # 5. Delivery & Courier Tracking Scams (5 questions)
    (
        "delivery-courier-tracking-scams",
        "You receive a text claiming 'Your parcel is held at the warehouse due to an incomplete address; click here to pay a Rs. 20 redelivery fee.' What is this?",
        "Standard courier customs clearance",
        "A delivery phishing scam designed to steal your payment card details and OTPs",
        "An official postal service upgrade",
        "A routine warehouse inventory check",
        "B",
        "Scammers lure victims with tiny redelivery fees so they enter credit/debit card details and OTPs on a fake courier checkout page."
    ),
    (
        "delivery-courier-tracking-scams",
        "A WhatsApp message about a missed parcel asks you to download 'TrackParcel_v2.apk' directly from a link. What is the danger?",
        "APK files sent outside official app stores are often malware/spyware that steal banking SMS and OTPs",
        "The file is too small to track packages",
        "It only works on desktop computers",
        "It automatically cancels your shopping order",
        "A",
        "Malicious Android APK files disguised as courier tracking apps steal SMS OTPs, contacts, and banking credentials."
    ),
    (
        "delivery-courier-tracking-scams",
        "How should you check the status of a package if you receive an unexpected missed-delivery alert?",
        "Click the shortened link in the text message",
        "Open the official retailer or courier app/website directly using your known tracking ID",
        "Call the random mobile number that sent the SMS",
        "Reply with your debit card number to confirm your address",
        "B",
        "Always check delivery statuses inside the official shopping platform or verified courier portal, never through unsolicited message links."
    ),
    (
        "delivery-courier-tracking-scams",
        "Which sign indicates a courier notification is likely fake?",
        "It addresses you generically ('Dear Customer') without mentioning the merchant or your actual tracking number",
        "It appears inside your verified shopping app order history",
        "It requires no fee or external app download",
        "It matches the exact tracking number from your order confirmation",
        "A",
        "Mass delivery scams omit real order details and push urgent links or small fee requests."
    ),
    (
        "delivery-courier-tracking-scams",
        "What happens if you enter your card details on a fake 'customs fee' courier website?",
        "Only the small fee shown on screen can ever be charged",
        "Attackers capture your full card number, CVV, and OTP to make large unauthorized purchases",
        "The courier immediately delivers your parcel faster",
        "Your bank automatically refunds fake site entries",
        "B",
        "The tiny fee is just bait; scammers immediately use your captured card details and OTP to drain larger amounts."
    ),

    # 6. Phone Call Vishing & Authority Impersonation (5 questions)
    (
        "phone-call-vishing-impersonation",
        "A caller claims to be from the 'Cyber Police / Customs Department', says a parcel with illegal items was linked to your ID, and demands you stay on a video call without telling anyone. What is this?",
        "A legitimate 'digital arrest' legal procedure",
        "A high-pressure vishing authority impersonation scam",
        "Standard postal verification",
        "A routine bank compliance audit",
        "B",
        "Law enforcement never conducts 'digital arrests' or demands secret payments over phone/video calls. Isolation and fear are classic vishing tactics."
    ),
    (
        "phone-call-vishing-impersonation",
        "Why do vishing scammers tell victims 'Do not hang up or speak to anyone else while we resolve this issue'?",
        "To save phone battery",
        "To isolate the victim so nobody can warn them it is a scam before they transfer money",
        "Because call lines are encrypted only on the first call",
        "To improve audio clarity",
        "B",
        "Scammers rely on panic and isolation; pausing to consult family or hang up breaks their psychological control."
    ),
    (
        "phone-call-vishing-impersonation",
        "Caller ID on your phone displays your bank's official customer care number, and the caller asks for your 6-digit OTP to block a fraudulent charge. Can you trust the caller ID?",
        "Yes, caller ID cannot be faked",
        "No, attackers can spoof caller IDs; never share OTPs or PINs over a call regardless of what number appears",
        "Yes, if the caller already knows your name",
        "Only if they promise to refund the money",
        "B",
        "Caller ID spoofing allows scammers to display legitimate bank or government numbers, and leaked data can give them your name."
    ),
    (
        "phone-call-vishing-impersonation",
        "What is the 'Golden Defense Rule' when someone calls claiming to be your bank's fraud team or IT helpdesk?",
        "Follow their instructions immediately while staying on the line",
        "Hang up and independently call back using the official number on your bank card or company directory",
        "Read out your MFA approval code so they can test your account",
        "Transfer your savings to a 'safe government account' they provide",
        "B",
        "Terminating the incoming call and dialing a trusted, independently verified number stops caller ID spoofing and vishing."
    ),
    (
        "phone-call-vishing-impersonation",
        "Someone calls pretending to be your company's IT support and asks you to approve a push notification on your authenticator app. What should you do?",
        "Approve it quickly so IT can finish maintenance",
        "Deny the request immediately and report the call to your official IT security team",
        "Read them your backup recovery codes instead",
        "Share your laptop password over the phone",
        "B",
        "Attackers trigger MFA fatigue or ask for push approvals during vishing calls to gain unauthorized login access."
    ),

    # 7. Social Media Account Takeover & Impersonation (5 questions)
    (
        "social-media-account-takeover",
        "An old friend messages you on Instagram: 'I got locked out of my account, can you screenshot and send me the login link that was just texted to your phone?' What is happening?",
        "Your friend genuinely needs a recovery favor",
        "Your friend's account was hijacked, and the scammer is trying to steal YOUR account reset link",
        "Instagram is testing group recovery",
        "Sending a link screenshot never affects your account",
        "B",
        "Scammers trigger a password reset for YOUR account, then trick you into forwarding the SMS reset link or code."
    ),
    (
        "social-media-account-takeover",
        "You receive a DM claiming 'Your page violated copyright rules and will be deleted in 24 hours; appeal at this link.' What is the likely goal?",
        "To help you protect your content",
        "A credential-harvesting phishing scam designed to steal your social media login and 2FA code",
        "Official Meta/X customer care outreach",
        "Automatic copyright registration",
        "B",
        "Platforms do not send urgent account-deletion threats via random DMs pointing to external appeal websites."
    ),
    (
        "social-media-account-takeover",
        "Which two-factor authentication (2FA) method provides stronger protection against SIM-swapping and SMS interception on social media?",
        "SMS text message codes only",
        "An Authenticator app (TOTP) or hardware security key/passkey",
        "Using your birthday as a backup PIN",
        "Disabling 2FA altogether",
        "B",
        "Authenticator apps and passkeys are bound to your device rather than your phone number, neutralizing SIM-swap attacks."
    ),
    (
        "social-media-account-takeover",
        "A relative's verified-looking social media profile suddenly posts guaranteed 300% crypto returns or messages asking for an urgent loan via UPI. What should you do?",
        "Send the money immediately because the profile photo matches",
        "Verify by calling your relative directly on a known phone number before sending any money",
        "Click the investment link to inspect it",
        "Share your bank OTP with the chat",
        "B",
        "Hijacked social profiles exploit trust with friends and family; always verify financial requests out-of-band by phone."
    ),
    (
        "social-media-account-takeover",
        "What regular account hygiene check helps detect if someone else has silently logged into your social media account?",
        "Posting a status asking if anyone hacked you",
        "Reviewing 'Active Sessions / Logged-in Devices' in security settings and revoking unknown devices",
        "Using the same password across all social apps",
        "Turning off login alerts",
        "B",
        "Auditing active sessions and enabling login alerts allows you to spot and terminate unauthorized access quickly."
    ),

    # 8. Spear Phishing & Business Email Compromise (BEC) (5 questions)
    (
        "spear-phishing-and-bec-defense",
        "How does Spear Phishing / BEC differ from mass generic spam?",
        "It always contains obvious spelling errors and lottery prizes",
        "It uses targeted research (OSINT) about your role, colleagues, or vendors to craft highly plausible requests",
        "It never uses email headers",
        "It only targets personal gaming accounts",
        "B",
        "BEC and spear phishing attackers research LinkedIn, company websites, and supplier names to impersonate executives or partners convincingly."
    ),
    (
        "spear-phishing-and-bec-defense",
        "You receive an email with your CEO's display name saying: 'I'm in a confidential meeting. Buy 5 gift cards urgently and email me the codes.' What should you do?",
        "Purchase the gift cards right away to impress the CEO",
        "Inspect the actual sender/Reply-To address and verify out-of-band; legitimate executives do not request urgent gift cards via email",
        "Reply to the email asking which store to use",
        "Use your personal credit card and expense it later",
        "B",
        "The urgent gift card pretext is a classic BEC executive impersonation scam using display-name spoofing."
    ),
    (
        "spear-phishing-and-bec-defense",
        "A known supplier emails Finance stating: 'Due to an audit, please wire all pending invoices to our new bank account attached below.' What is the mandatory defense?",
        "Update the vendor's bank account immediately from the email attachment",
        "Call the supplier using a previously verified phone number from your vendor master record (never a number in the email) to confirm",
        "Reply to the same email asking 'Are you sure?'",
        "Send half the payment first to test the new account",
        "B",
        "Out-of-band voice verification using a known, pre-existing phone number is the gold standard to stop invoice/bank-change BEC fraud."
    ),
    (
        "spear-phishing-and-bec-defense",
        "Why should you inspect both the 'From' address and the 'Reply-To' header on executive or vendor emails?",
        "Attackers often spoof a friendly display name while setting a completely different external Reply-To domain",
        "Reply-To headers automatically encrypt attachments",
        "It makes the email font easier to read",
        "Email clients hide spam if Reply-To is checked",
        "A",
        "Display-name spoofing and mismatched Reply-To addresses redirect your responses straight to the attacker's inbox."
    ),
    (
        "spear-phishing-and-bec-defense",
        "An HR employee receives an email purportedly from a senior manager asking to redirect their payroll direct deposit to a new bank account. What is the safest policy?",
        "Process the change immediately if the email sounds polite",
        "Require employee portal authentication or live out-of-band verification before changing payroll bank details",
        "Ask for a photo of a blank check via email",
        "Change it for one pay cycle as a test",
        "B",
        "Strict verification protocols for payroll and wire changes prevent costly Business Email Compromise losses."
    ),

    # 9. Work-From-Home & Fake Job Offer Scams (5 questions)
    (
        "fake-job-offers-work-from-home-scams",
        "An unsolicited WhatsApp message offers Rs. 3,000/day for liking YouTube videos or rating hotels from home. After paying you Rs. 150 initially, they ask you to deposit Rs. 5,000 into a 'VIP task' to unlock higher earnings. What is this?",
        "A legitimate freelance marketing opportunity",
        "A classic prepaid 'task scam' designed to build false trust before stealing larger deposits",
        "Standard corporate internship onboarding",
        "A government skill-development stipend",
        "B",
        "Task scams pay small initial amounts as bait, then trap victims into depositing escalating sums that can never be withdrawn."
    ),
    (
        "fake-job-offers-work-from-home-scams",
        "What is a universal red flag of a fraudulent job offer or recruiter?",
        "Scheduling a video interview through an official company careers email",
        "Asking candidates to pay registration fees, security deposits, or recharge balances to start working",
        "Providing a clear job description on the company's official careers page",
        "Asking about your relevant project experience",
        "B",
        "Legitimate employers pay their workers; they NEVER require candidates to deposit money or buy crypto/gift cards to work."
    ),
    (
        "fake-job-offers-work-from-home-scams",
        "In a Telegram 'VIP job group', dozens of members constantly post screenshots of huge daily profits. Why should you remain skeptical?",
        "Group chats are typically filled with fake bot/accomplice accounts operated by scammers to create social proof",
        "Telegram automatically verifies all income screenshots",
        "It means the company is publicly listed",
        "Only real employees can join Telegram groups",
        "A",
        "Scammers populate group chats with shill accounts celebrating fake payouts to pressure victims into depositing more money."
    ),
    (
        "fake-job-offers-work-from-home-scams",
        "A fake recruiter sends an offer letter from 'hr-tcs-careers@gmail.com' without ever conducting a real interview. What should you verify?",
        "Nothing, free Gmail addresses are standard for major multinational HR teams",
        "Verify the recruiter's official corporate domain and confirm the job listing on the company's official careers portal",
        "Pay the background-check fee immediately",
        "Send scanned copies of your PAN/Aadhaar/bank details to secure the slot",
        "B",
        "Large enterprises recruit from official corporate domains (not free @gmail.com accounts) and never skip real hiring processes."
    ),
    (
        "fake-job-offers-work-from-home-scams",
        "If a recruiter mails you a fake check and asks you to deposit it and transfer part of the money to a 'vendor' for work-from-home equipment, what happens?",
        "The check is guaranteed real once your bank shows temporary funds",
        "The check will bounce days later and you will be held liable for the entire amount transferred out",
        "The vendor will ship a free laptop anyway",
        "Banks absorb losses from fake employment checks",
        "B",
        "Fake check overpayment scams exploit bank funds-availability rules; when the check bounces, the victim loses the money they sent."
    ),

    # 10. Remote Access Trojan & Fake Support Scams (5 questions)
    (
        "remote-access-fake-tech-support",
        "A full-screen browser popup with loud siren audio warns 'Your Windows PC is infected! Call Microsoft Support at 1800-XXX-XXXX immediately.' What is this?",
        "An authentic operating system kernel alert",
        "A malicious tech support scareware webpage designed to trick you into calling scammers",
        "A scheduled Windows Defender scan",
        "An official ISP fiber diagnostic screen",
        "B",
        "Legitimate companies like Microsoft, Apple, or Google NEVER display browser popups with phone numbers asking you to call them."
    ),
    (
        "remote-access-fake-tech-support",
        "What is the safest way to close a frozen full-screen fake virus warning in your browser?",
        "Call the toll-free number shown on the screen",
        "Press Esc, Alt + F4, or open Task Manager (Ctrl + Shift + Esc) to force-close the browser",
        "Download the cleanup tool offered on the popup",
        "Enter your credit card to renew antivirus protection",
        "B",
        "It is just a webpage in full-screen mode; closing the browser via Task Manager or Alt+F4 exits it harmlessly."
    ),
    (
        "remote-access-fake-tech-support",
        "During a fake support call, the scammer opens Command Prompt, runs the harmless 'tree' command, and claims the scrolling list shows 'hackers inside your PC'. What is their goal?",
        "Performing a genuine forensic audit",
        "Using normal harmless system output to scare you into paying or granting remote access",
        "Updating your computer's BIOS safely",
        "Removing browser cookies",
        "B",
        "Scammers routinely abuse harmless commands like 'tree', 'netstat', or Event Viewer warnings to convince non-technical users they are hacked."
    ),
    (
        "remote-access-fake-tech-support",
        "Why do tech support scammers instruct victims to install AnyDesk, TeamViewer, or UltraViewer?",
        "To improve your Wi-Fi speed",
        "To gain remote control of your screen, steal banking credentials, blank your display, or install persistent malware",
        "Because Windows requires third-party apps for updates",
        "To encrypt your hard drive safely",
        "B",
        "Granting remote desktop control lets attackers watch you log into banking portals, transfer funds, or deploy backdoors."
    ),
    (
        "remote-access-fake-tech-support",
        "If you accidentally allowed a fake support caller onto your computer via a remote-access tool, what should you do immediately?",
        "Keep the computer connected so they can finish",
        "Disconnect the device from the internet, uninstall the remote tool, run a full antivirus scan, and change banking/email passwords from a clean device",
        "Pay them via gift cards so they leave your files alone",
        "Restart the browser and keep using the same passwords",
        "B",
        "Cutting network connectivity immediately stops active remote control, and changing passwords from a clean device protects compromised accounts."
    ),
]


def seed_quiz_questions():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    inserted = 0

    try:
        for slug, q_text, opt_a, opt_b, opt_c, opt_d, correct, explanation in STARTER_QUESTIONS:
            cursor.execute("SELECT module_id FROM learning_modules WHERE slug = %s", (slug,))
            mod = cursor.fetchone()
            if not mod:
                continue

            module_id = mod["module_id"]

            # Avoid duplicate questions
            cursor.execute("SELECT question_id FROM quiz_questions WHERE module_id = %s AND question_text = %s", (module_id, q_text))
            if cursor.fetchone():
                continue

            cursor.execute(
                """
                INSERT INTO quiz_questions (module_id, question_text, option_a, option_b, option_c, option_d, correct_option, explanation)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (module_id, q_text, opt_a, opt_b, opt_c, opt_d, correct, explanation)
            )
            inserted += 1

        connection.commit()
        print(f"Quiz seed complete: {inserted} questions inserted.")
    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    seed_quiz_questions()
