# NELLY Facebook Helper (Chrome add-on)

Fills in ONE Facebook Marketplace listing from a Facebook pickup item (`fbToday`) on the NELLY review page.
The person checks it and taps Next and Publish. The add-on never does.

## Set it up (once, on the computer where Eric is signed in to Facebook)
1. Unzip the folder and keep it somewhere it won't be moved or deleted.
2. In Chrome, open `chrome://extensions` and turn on **Developer mode** (top right).
3. Click **Load unpacked** and pick the `NELLY-Facebook-Helper` folder.
4. Reload the NELLY review page. Facebook items now show a **Fill in on Facebook** button.

## Use it
1. On the review page, tap **Fill in on Facebook**.
2. On the Facebook tab, tap **Fill it in** in NELLY's box.
3. Check everything. Tap Next and Publish yourself.
4. Go back to NELLY and tap **I posted it**.

## Limits, on purpose
- Facebook-only pickup items. Anything on eBay or Etsy has no button, so an item can't sell twice. Facebook has no take-down link to NELLY yet.
- One item at a time, only when tapped. No bulk posting, no reading other listings, nothing that hides it from Facebook.
- Facebook's terms (3.2.3) limit automated tools, so there is some risk to the account.
- Chrome on a phone can't run add-ons. The Copy buttons on the review page still work on a phone.

## When Facebook changes its page
The box marks each part it could not fill with ✗. Labels it looks for are in `facebook.js`: Title, Price, Category, Condition, Description.
