# Iron Memory User Guide 🏠

Welcome to **Iron Memory**: one tidy place for your notes, your
income and expenses, and your important dates — all saved on
your own device.

This guide explains how to use the app step by step once it is
open. How to **download the app and run it on your device** is
explained in the video that comes with this app.

---

## Creating an account and signing in

1. On the **Create account** page, fill in:
   - The **username** you will sign in with.
   - Your **email address**.
   - Your **phone number** — it is required; it is also used
     when signing in and when notes are shared with you.
   - Your **password** (at least 8 characters), entered twice.
2. If the username, email, or phone number is already used by
   another account, a message tells you **exactly which field**
   is taken, and what you typed stays in the form so you only
   correct the wrong field.
3. To **sign in**, enter your username **or phone number** with
   your password.
4. You stay signed in until you press **Log out**, which ends
   your session completely. Private pages only open after a
   correct sign-in.

> For a quick try there is a browse-only trial mode: username
> `demo` and password `123456` — you can look around the whole
> app, but nothing is saved under the trial name; create your
> account from the registration page to add your own data.

## The home page

When you sign in you will see a place at the top with
**today's date and the clock**, updated every second.

Below it there are two halves side by side:

- In one half: **Today's tasks**. Press **+** to add a task,
  and press the circle next to any task to mark it done (✓).
  The list scrolls when tasks are many; each task has a
  delete button, and there is a button to delete all tasks
  at once. Each task stays for its own day only: if you open
  the app on a new day and find tasks from previous days, a
  **warning** tells you they are not today's tasks and will
  be deleted. Copy them first with the copy button if you
  want to keep them, then press the final-delete button to
  start the new day's tasks. Old tasks are never deleted
  without this warning.
- In the other half: a card with your **latest note** and a
  **“View all notes”** button that takes you to the notes
  service, and another card with your **nearest date**: the
  closest upcoming one with how many days remain, or, if
  none is upcoming, the last date that passed.

Below these two halves comes the **second-screen panel** as
before: upload pictures and videos from your device, arrange
and delete them, and choose the display mode. Finally, before the second-screen panel, in the center
there is a big button to open all services.

- You can switch between **day mode and night mode** with
  the button at the top, and your choice is remembered.

## Notes 📝

- Press **“Add note”** to write a new note: a title, content,
  and a ready-made category from the list (or “something
  else”). You may also **pin** it so it always stays on top.
- Writing is simple and tidy: make a word **bold** by putting
  two stars around it (`**like this**`), write a big heading
  by putting `#` at the start of a line, and a bulleted list
  by putting `-` at the start of each line. The text is
  formatted live while you type.
- **Search** is available in a large bar at the top of the
  notes list.
- In lists you only see the first **two lines** of each note,
  to save space. Press **“Read the full note”** before editing
  or deleting to see the whole formatted text on its own page.
- **Sharing**: share any note with someone who has an account
  in the app by typing **the phone number of their account**,
  choosing whether they can only read or also edit.
- Notes have two places:
  - **My notes**: only your own notes (including ones you
    shared with others).
  - **Shared notes**: what you shared with others and what
    was shared with you. It has its own button under “Add
    note”. Someone a note was shared with does not see it in
    their main list — only here.
- **Pinning belongs to the note owner alone**: a person the
  note was shared with (even with edit permission) can change
  the text, but cannot pin it or unpin the owner's pin.

## Finances 💰

- When you open it you see **today only**: today's income,
  today's expenses, and today's balance. The month balance is
  never shown unless you ask for it.
- To add a movement press the add button and fill in: the
  type (**income** or **expense**), the title, the amount,
  the category, the date, and a note if you wish. You can
  edit or delete any movement later.
- The **“Month balance”** button opens a panel where you pick
  **any month** to see its income, expenses, and balance.

## Events ⏳

- Save an important date: a title, a short description, the
  date, a category, and choose **how many days before you
  want a reminder** (for example 3 days before).
- Every event shows a clear **countdown**: “N days left” or
  “Today!”.
- There is a large search bar at the top of the list, and
  adding/editing happens on its own tidy page, just like
  notes.

## Pictures, videos, and the second screen 📺

- From the home page you can **upload pictures and videos
  from your device** (common picture formats such as JPG and
  PNG, and videos such as MP4) to show later on the display
  screen.
- In the second-screen panel you arrange pictures and videos
  with arrow buttons, delete what you no longer want, and
  choose whether to show **pictures** or **video**, and which
  video plays first.
- The **“Open second screen”** button opens a full-screen
  display window that you put on another screen (a TV or a
  second computer) in your workplace.
- How the display behaves:
  - In picture mode the picture changes every **10 seconds**
    in the order you set.
  - In video mode each video plays **from start to finish**,
    and when it ends the display automatically moves to the
    next video. Tapping the screen only toggles the sound —
    it never skips the video.

## Your data and its backup copies 💾

- All your data is saved **on your own device**; it never
  leaves your device unless you ask it to.
- On the **Custom Version** page you can download a **copy
  of your data only** in a single file — keep it as a safe
  backup. Nobody else's data is ever downloaded.
- This version runs on your own device, and your data never
  leaves it: you alone decide who enters it, with your
  account and password. If you want to open your app from
  anywhere on the internet, that is done by renting a
  **VPS server** that runs all the time — explained on the
  Custom Version page too.

## The custom version of the project

- Iron Memory is an **open-source project**: you can look at
  its code, run it, and modify it on your device.
- The project is currently in its **trial phase**.
- On request, a **custom version** tailored to your project
  or activity can be made **starting from DZD 20,000**, with
  **three services added according to your request**. To
  agree on the details, contact the developer.

## Contacting the developer

- **Developer: Ramzy Kara**
- To contact me and follow my work (GitHub and more):
  <https://link.me/ramzy_kara>
- **Discord** — the latest news and updates about the
  project are published there:
  <https://discord.gg/tGUN4NjsU>

## Frequently asked questions

**I forgot my password.**
There is no automatic password recovery. Sign in with the
trial account (`demo` / `123456`) to have a look, or create
a new account.

**Where is my data saved?**
In the server's configured database: on Supabase when a database
URL is set, otherwise in a local file on this device (local trial
only). The current storage location is shown at the bottom of
every page. Take a backup copy of your data
regularly from the “Custom Version” page (Download my data button) and keep it somewhere
safe.


---

*Iron Memory — a simple app to organise your notes, money,
and dates, saved on your own device.*
