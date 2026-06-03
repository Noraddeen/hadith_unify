import re
import pandas as pd

def clean_only_text_digits(text):
    if not text: return ""
    # Split by HTML tags to isolate text for cleaning
    parts = re.split(r'(<[^>]*>)', text)
    cleaned_parts = []
    
    for part in parts:
        if part.startswith('<') and part.endswith('>'):
            cleaned_parts.append(part) # Preserve tags
        else:
            # Clean technical codes and digits in text nodes
            node = re.sub(r'/\d+', ' ', part)
            node = re.sub(r'\$\d+', ' ', node)
            node = re.sub(r'@.*?@', ' ', node)
            node = re.sub(r'\d+', '', node)
            node = re.sub(r'\*', '', node)
            node = node.replace('""', '"') # Keep single quotes if needed, remove doubles
            cleaned_parts.append(node)
            
    result = "".join(cleaned_parts)
    return re.sub(r'\s+', ' ', result).strip()

narrative_links = ["أخبرنا", "حدثنا", "حدثني", "أخبرني", "عن", "سمعت", "قال", "قالت", "أخبرناه", "حدثناه", "أخبرهم", "أنبأنا", "أخبرت", "أخبرتني"]

def transform_hadith_logic(text):
    if pd.isna(text) or not isinstance(text, str): return ""
    
    # 1. Name Tagging (Rawi vs lastRawi)
    # We find L-codes and look for /93 markers in their immediate vicinity
    matches = list(re.finditer(r'L\d+', text))
    for m in reversed(matches):
        l_id = m.group(0)
        pos_start = m.start()
        pos_end = m.end()
        
        # Identify the name preceding the L-code
        lookback_limit = max(0, pos_start - 70)
        lookback_text = text[lookback_limit:pos_start]
        boundary_pattern = r'(أخبرنا|حدثنا|حدثني|أخبرني|عن|سمعت|قال|قالت|أخبرناه|حدثناه|أنبأنا|،|:|/|\$|@|\.|\n)'
        boundaries = list(re.finditer(boundary_pattern, lookback_text))
        name_raw = lookback_text[boundaries[-1].end():].strip() if boundaries else lookback_text.strip()
        
        # Proximity check for /93
        window_start = max(0, pos_start - len(name_raw) - 15)
        window_end = min(len(text), pos_end + 15)
        proximity_text = text[window_start:window_end]
        
        class_name = "lastRawi" if "/93" in proximity_text else "rawi"
        
        # Clean the name
        clean_name = re.sub(r'/\d+|\d+|\$|\*', '', name_raw).strip()
        if not clean_name: clean_name = "فلان"
        
        wrapped_name = f'<span id="{l_id}" class="{class_name}">{clean_name}</span>'
        text = text[:pos_start - len(name_raw)] + wrapped_name + text[pos_end:]

    # 2. Segmentation (Isnad and Context)
    first_27 = text.find("/27")
    if first_27 != -1:
        isnad_part = text[:first_27]
        remainder = text[first_27:]
        # Wrap /27 ... /27 and keep text in between
        remainder = re.sub(r'/27\s*(.*?)\s*/27', r'<span class="context">\1</span>', remainder, flags=re.DOTALL)
        full_html = f'<span class="isnad">{isnad_part}</span>' + remainder
    else:
        full_html = f'<span class="isnad">{text}</span>'

    # 3. Narrative Link Highlighting (only within context sections)
    def highlight_narrative_links(text):
        for link in narrative_links:
            diacritics = r'[\u064B-\u0652]*'
            pattern = diacritics.join(list(link)) + diacritics
            text = re.sub(f'({pattern})(?![آ-ي]|[^<]*>)', r'<span class="narrative-link" data-link-id="link">\1</span>', text)
        return text
    
    # Apply highlighting only within context spans
    full_html = re.sub(r'<span class="context">(.*?)</span>', lambda m: f'<span class="context">{highlight_narrative_links(m.group(1))}</span>', full_html, flags=re.DOTALL)

    # 4. Final Cleanse (Remove remaining /26, /20, /94, etc.)
    full_html = clean_only_text_digits(full_html)

    return f'<div class="hadith-container" dir="rtl">\n  {full_html}\n</div>'

# --- Main Execution ---
print("Processing Hadiths...")
df = pd.read_csv('hadiths.csv', encoding='utf-8-sig')

# Process the main content
df['hadith_html'] = df['full_hadith'].apply(transform_hadith_logic)

# --- Re-Bind Unified Logic ---
print("Generating unified HTML with chapter context...")
hadith_indices = df[df['hadith_html'].notna()].index.tolist()
df['hadith_html_unified'] = None

for i in range(len(hadith_indices)):
    idx = hadith_indices[i]
    prev = hadith_indices[i-1] if i > 0 else -1
    nxt = hadith_indices[i+1] if i < len(hadith_indices)-1 else len(df)
    
    # Collect introductory notes (pref) and scholar notes (suff)
    pref = "".join([f'<h3 class="section-header">{str(df.at[j, "matn"])}</h3>\n' if str(df.at[j, "matn"]).startswith(("القول", "قوله")) else f'<div class="intro-note">{str(df.at[j, "matn"])}</div>\n' for j in range(prev+1, idx)])
    suff = "".join([f'<div class="scholar-note">{str(df.at[j, "matn"])}</div>\n' for j in range(idx+1, nxt) if not str(df.at[j, "matn"]).startswith(("القول", "قوله"))])
    
    unified = f'<div class="chapter-context">\n  {pref}</div>\n' + df.at[idx, 'hadith_html']
    
    if suff: 
        # Inject analysis notes before the closing tag of the hadith container
        unified = unified.replace('</div>', f'  <div class="analysis-wrap">\n    {suff}  </div>\n</div>', 1)
    
    df.at[idx, 'hadith_html_unified'] = unified

# Save to Excel
df.to_excel('hadiths_unified_v2_2.xlsx', index=False)
print("Complete. Saved to hadiths_unified_v2_2.xlsx")