# FIFA World Cup 2026 Player Statistics Scraper

This repository contains Python scripts designed to scrape and compile a comprehensive dataset of all football players who participated in the **2026 FIFA World Cup**. The goal of this project was to gather a rich dataset featuring 55 statistical attributes across various categories (Identity, Playing Time, Attacking, Passing, Defending, and Goalkeeping).

Currently, the dataset successfully contains the foundational profile data for all **1,248 players across 48 national teams**. Advanced match statistics remain empty due to aggressive anti-bot protections from major sports data providers.

## The Journey & Trial and Error

Building this scraper was a journey filled with hurdles, primarily dealing with modern web scraping protections. Here is the documentation of our trial and error process:

1. **Attempt 1: Direct Scraping via FBref (Sports Reference)**
   * **Approach:** Using `requests` and `BeautifulSoup` to scrape the highly detailed stats from FBref.com.
   * **Result:** **Failed**. FBref uses Cloudflare Turnstile, an enterprise-level bot protection. All automated HTTP requests were instantly met with a `403 Forbidden` error.

2. **Attempt 2: Browser Automation via Selenium**
   * **Approach:** Utilizing `selenium` with a Headless Chrome WebDriver to simulate a real user browser and bypass Cloudflare.
   * **Result:** **Failed**. Even with a real browser engine, Cloudflare detected the automation. Furthermore, the tables on FBref were dynamically loaded or hidden, causing the parser to timeout while waiting for elements to render.

3. **Attempt 3: Reverse-Engineering SofaScore API**
   * **Approach:** Inspecting network traffic to find SofaScore's internal JSON API endpoints to fetch top player statistics (goals, xG, assists, tackles, etc.).
   * **Result:** **Failed (Regional/ISP Block)**. The API requests encountered SSL Certificate Mismatch errors. When attempting to bypass SSL verification (`verify=False`), the requests returned HTML block pages injected by the local ISP (Internet Positif in Indonesia), rather than the expected JSON data.

4. **Attempt 4: Wikipedia DOM Parsing**
   * **Approach:** Shifting the strategy to scrape the official "2026 FIFA World Cup squads" page on Wikipedia.
   * **Result:** **Success!** After heavy debugging of Wikipedia's complex HTML structure (where `h2` denoted Groups, `h3` denoted Teams, and `table.wikitable` contained the rosters), the script successfully parsed the entire dataset. It accurately linked all 53 wikitable chunks to their respective 48 countries and extracted core attributes like Position, Age, Club, and International Caps/Goals.

## Repository Structure & Documentation

* **`scraper.py`**
  * **Function:** The main, fully functional script. It fetches the Wikipedia page, iterates through the DOM to associate team headings with their respective roster tables, cleans up the text, normalizes position codes, and generates the final CSV files.
* **`enrich_stats.py`**
  * **Function:** An experimental script intended to fetch advanced statistics from SofaScore's API and merge them into the master CSV. Currently blocked by SSL/ISP issues, but serves as a solid foundation if you have a VPN or a premium API key.
* **`debug_wiki.py`, `debug_headings.py`, `check_wiki_main.py`, `check_wiki_stats.py`, `find_sofascore_ids.py`**
  * **Function:** Various debugging scripts used during the trial and error phases to inspect Wikipedia's DOM structure, discover SofaScore's Tournament/Season IDs, and test different parsing strategies.
* **`requirements.txt`**
  * **Function:** Contains the required Python libraries to run the project.
* **`statistik_pemain_pialadunia2026.csv`**
  * **Function:** The final output dataset containing all 1,248 players and 55 predefined attribute columns.
* **`statistik_kiper_pialadunia2026.csv`**
  * **Function:** A filtered output dataset containing only the 145 goalkeepers.

## How to Use

1. **Clone the repository**
2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Run the main scraper:**
   ```bash
   python scraper.py
   ```
   *This will run the Wikipedia scraper, output logs to the terminal, and generate the two CSV files in the current directory.*

## Dataset Attributes

The generated CSV contains 55 columns, structured around the ideal attributes for football analytics. *Note: As mentioned in the journey, advanced match stats are currently empty (`NaN`) due to scraping blocks.*

* **Identity:** `player_name`, `country`, `group`, `position`, `age`, `birth_year`, `jersey_number`, `club`, `international_caps`, `international_goals`
* **Playing Intensity:** `matches_played`, `starts`, `subs_on`, `subs_off`, `minutes_played`
* **Attacking Contribution:** `goals`, `goals_non_penalty`, `penalties_scored`, `penalties_attempted`, `assists`, `shots`, `shots_on_target`, `shots_on_target_pct`, `xg`, `xa`
* **Passing / Playmaking:** `passes_completed`, `passes_attempted`, `pass_accuracy_pct`, `key_passes`, `crosses`, `progressive_passes`, etc.
* **Defending / Discipline:** `tackles_won`, `interceptions`, `clearances`, `aerials_won`, `aerials_lost`, `blocks`, `errors`, `yellow_cards`, `red_cards`, etc.
* **Goalkeeping:** `saves`, `clean_sheets`, `goals_against`, `goals_against_per_90`, `penalty_saves`, `save_pct`

## Contributing & Next Steps

To fully populate the advanced match statistics (like xG, Tackles, Passes), this project would benefit from integrating a paid sports data provider (such as API-Football or Sportmonks). If you have an API key, you can easily modify `enrich_stats.py` to map your API's JSON response to our 55-column standard dataset.
