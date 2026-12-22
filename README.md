# DEDM 0.1.3 · Windows preview

DEDM একটি স্থানীয় ওপেন সোর্স ডাউনলোড ম্যানেজার। নিজের বা অনুমতি পাওয়া মিডিয়া ও ফাইলের জন্য ব্যবহার করুন। এটি IDM-এর সম্পূর্ণ বিকল্প হিসেবে যাচাই করা হয়নি।

## এই পিসিতে

DEDM.exe চালান। New download থেকে এক লাইনে একটি লিংক দিন। ফরম্যাট বেছে Add to queue চাপুন। Downloads ফোল্ডারের DEDM সাবফোল্ডারে প্রতিটি কাজের আলাদা ফোল্ডার হয়। ডাউনলোডের পাশের ফোল্ডার বাটন দিয়ে সেটি খুলুন। Remove ও Clear finished তালিকা পরিষ্কার করে, ফাইল রেখে দেয়।

## টিমের নতুন পিসিতে

1. Windows x64, Python 3.12 x64 ও Python Launcher, .NET Framework 4.x এবং Microsoft Edge WebView2 Runtime লাগবে। অফিসিয়াল সরবরাহকারীর সফটওয়্যার ব্যবহার করুন।
2. ZIP ফাইলটি ব্যবহারকারীর লেখার অনুমতি আছে এমন স্থানীয় ফোল্ডারে extract করুন। Setup.cmd চালান। ইন্টারনেট সংযোগ লাগবে। এটি .venv-এ লাইব্রেরি ইনস্টল করে এবং Launcher.cs থেকে DEDM.exe তৈরি করে। Windows-এর কোনো নিরাপত্তা সতর্কতা এড়িয়ে যাবেন না।
3. DEDM.exe চালান। এটি লোকাল লঞ্চার, একা অন্য কম্পিউটারে কপি করলে কাজ করবে না। চালু থাকা অবস্থায় অ্যাপটি সরাবেন না।

## Chrome ও Edge

1. DEDM-এ Pair browser থেকে Show extension folder বেছে নিন। Chrome-এ chrome://extensions অথবা Edge-এ edge://extensions খুলুন। প্রতিষ্ঠানের বিধি মেনে Developer mode এবং Load unpacked থেকে extension ফোল্ডার বাছুন।
2. এক্সটেনশনের পপআপে অ্যাপের session code পেস্ট করে Pair চাপুন। ব্রাউজার বা অ্যাপ পুনরায় চালালে আবার পেয়ার করুন। কোড কাউকে দেবেন না।
3. ভিডিও ট্যাব রিলোড করুন। দৃশ্যমান HTML ভিডিওর ওপরে ↓ DEDM চাপুন। ↓ DEDM · Page দেখালে শুধু পেজের লিংক পাঠানো হবে। বিশেষ প্লেয়ার বা বন্ধ shadow DOM-এ বাটন নাও আসতে পারে। অনুমতি থাকা পেজে এক্সটেনশনের Send current page ব্যবহার করতে পারেন।
4. অ্যাপে পাঠানো লিংক এবং উৎস যাচাই করে তারপর Add to queue চাপুন। নিজের হাতে বেছে নেওয়া ছাড়া কোনো অচেনা বা অভ্যন্তরীণ নেটওয়ার্কের লিংক ডাউনলোড করবেন না।

Extension runs on HTTP(S) pages to detect video elements. Limit site access through browser settings where appropriate. It does not read cookies, inspect network traffic or send URLs automatically. A user click offers the selected URL to the paired loopback receiver on 127.0.0.1 port 49683. The app starts the receiver only after Pair browser. A fresh code is created per app session. Do not expose this port. No DEDM cloud account or analytics.

## লগইন করা সাইটে ভিডিও সেভ

1. আগের সংস্করণ থাকলে chrome://extensions থেকে DEDM একবার Reload করুন। এরপর লগইন করা প্রোফাইলে ভিডিওর ট্যাব রিলোড করুন। টুলবারে DEDM খুলুন।
2. **Download with Chrome login** সক্রিয় থাকলে চাপুন। ব্রাউজার ওই সাইটে আপনার বর্তমান সেশন ব্যবহার করে ফাইল চাইবে। ডেস্কটপ অ্যাপ চালানো বা পেয়ার করার প্রয়োজন নেই। ফলাফল ব্রাউজারের Downloads তালিকায় দেখুন। অনুরোধ পাঠালেই ফাইল সেভ হয়েছে ধরে নেবেন না।
3. **Show site download** দেখালে সাইটের নিজস্ব বাটন বা লিংক খুঁজে পেতে সেটি চাপুন। হাইলাইট করা বাটনটি যাচাই করে পেজে নিজে ক্লিক করুন। এই পদ্ধতিতে সাইটের নিজস্ব অফলাইন সুবিধাও ব্যবহার করা যায়।
4. প্লেয়ারে ডাউনলোড বন্ধ থাকলে এবং আলাদা লিংক না পেলে সাইটের কাছে অফলাইন সুবিধা সম্পর্কে জানুন।

সরাসরি সেভের জন্য মূল পেজে একটিমাত্র স্পষ্ট ভিডিও ডাউনলোড লিংক (HTML download) অথবা ব্রাউজারের কন্ট্রোলসহ একটি ডাউনলোডযোগ্য ভিডিও স্ক্রিনে দৃশ্যমান থাকতে হবে। নিরাপদ পেজের সঙ্গে ফাইলের প্রোটোকল, হোস্ট ও পোর্ট মিলতে হবে। সমর্থিত ফাইলের ধরন MP4, WebM, MOV, M4V ও MKV। এমবেড করা প্লেয়ার থেকে সরাসরি সেভ করা হয় না। পেজে ফাইল বদলে গেলে আবার পপআপ খুলুন।

এই অপশন কোনো কুকি পড়ে না। ভিডিওর URL বা সেশন ডেস্কটপে পাঠায় না। **Send current page** ও ভিডিওর **↓ DEDM** বাটন দিয়ে ডেস্কটপ কিউতে শুধু লিংক পাঠানো হয়। ডেস্কটপ অ্যাপের অনুরোধে Chrome-এর লগইন থাকে না।

## সমস্যা হলে

- Local receiver off দেখালে অ্যাপে Pair browser চাপুন। হাত দিয়ে লিংক যোগ করতে পেয়ারিং লাগে না। Browser verified মানে এই সেশনে সংযোগ যাচাই হয়েছে। অ্যাপ বা ব্রাউজার পুনরায় খুললে আবার পেয়ার করুন।
- ডেস্কটপ 0.1.0 চলমান থাকলে নতুন এক্সটেনশনে কোড সেভ হলেও যাচাই হয়নি লেখা আসতে পারে। তখন একটি অনুমোদিত লিংক পাঠিয়ে অ্যাপের ফর্মে সেটি দেখুন। অ্যাপ পুনরায় খোলার আগে কিউতে সেভ না করা লিংক হারানোর বিষয়টি মনে রাখুন।
- Failed এন্ট্রিতে Details চাপুন। HTTP 500 মানে সার্ভার অনুরোধে ত্রুটি ফিরিয়েছে। অ্যাপের সঙ্গে ব্রাউজার পেয়ার করলেও ব্রাউজারের লগইন বা কুকি অ্যাপে যায় না।
- প্লেয়ার nodownload নির্দেশ দিলে, এনক্রিপ্টেড মিডিয়া শনাক্ত হলে বা ভিডিওটি লাইভ ডিভাইস স্ট্রিম হলে ওই ভিডিওতে বাটন লুকানো থাকে। অনুমোদিত অফলাইন কপির জন্য সরবরাহকারীর Download বা Offline সুবিধা দেখুন।

## Formats and limits

- Best video uses yt-dlp for supported video pages, MP4, HLS and DASH. Resolution caps need format metadata. Audio only exports MP3. EN/BN sidecar subtitles require available tracks. A playlist is limited to one video.
- Direct file handles original file URLs including PDF and ZIP. Up to four concurrent byte ranges are used when a strong ETag and range support are present. Changed validators stop assembly. Other hosts may restart from zero. Hover over the completed filename for SHA-256. Unsupported filename extensions gain a .download suffix. Treat downloaded files as untrusted.
- Preferences allows 1–4 concurrent jobs. Per-job throttling is approximate, especially with fragmented media. Pause is cooperative. Some processing must finish. Resume depends on server support and valid links. No automatic refresh of expired URLs.
- Keep the app running for schedules. Saved queue is opt-in under %LOCALAPPDATA%/DEDM/queue.json. URLs containing ? or # are excluded. Other URLs may contain secrets in paths. Keep saving off for sensitive links. File names and partial data remain on disk after removal. No secure storage or guaranteed redaction of downloaded filenames.
- Some sources require provider support, a separate runtime, login, geographic availability or official offline access. No DRM circumvention, password handling, paywall bypass, cookie capture or automated challenge solving. No universal site guarantee. Video support depends on upstream extractors.

## Local verification

Run from the project directory after setup.

    .venv\Scripts\python.exe -m unittest -v test_dedm
    node --test test_extension.cjs

Python tests use a temporary local HTTP server and synthetic audio/video. JS tests use a simulated browser environment and need a recent Node.js. For optional browser tests use a separate Python environment with imageio-ffmpeg and Playwright. Run python -m playwright install chromium, then python test_browser.py. The test uses a disposable Chromium profile and local fixture. Chrome pairing was tested on Windows. Edge and setup on a different PC remain unverified.

## License and provenance

MIT for DEDM source. The source archive excludes the Python environment, third-party binaries, downloaded files and user settings. Dependencies installed separately retain their own licenses, including yt-dlp, imageio-ffmpeg, the selected FFmpeg build, pywebview and WebView2. Review applicable licenses before redistributing binaries. AI-assisted implementation and tests. No claim of independent human audit.

