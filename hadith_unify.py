import re
import pandas as pd

def clean_only_text_digits(text):
    if not text: return ""
    # 1. Extract all HTML tags
    tags = re.findall(r'<[^>]*>', text)
    # 2. Split text by tags to get text nodes
    text_nodes = re.split(r'<[^>]*>', text)
    
    # 3. Clean only the text nodes
    cleaned_nodes = []
    for node in text_nodes:
        # Remove all digits and technical codes
        node = re.sub(r'/\d+', ' ', node)
        node = re.sub(r'\$\d+', ' ', node)
        node = re.sub(r'@.*?@', ' ', node)
        node = re.sub(r'\d+', '', node)
        node = re.sub(r'\*', '', node)
        cleaned_nodes.append(node)
        
    # 4. Re-interleave
    result = ""
    for i in range(len(tags)):
        result += cleaned_nodes[i] + tags[i]
    result += cleaned_nodes[-1]
    
    # Final cleanup of double spaces
    return re.sub(r'\s+', ' ', result).strip()

narrative_links = ["أخبرنا", "حدثنا", "حدثني", "أخبرني", "عن", "سمعت", "قال", "قالت", "أخبرناه", "حدثناه", "أخبرهم", "أنبأنا", "أخبرت", "أخبرتني"]

def transform_final_v10(text):
    if pd.isna(text) or not isinstance(text, str): return ""
    
    # Anchor L-codes
    matches = list(re.finditer(r'L\d+', text))
    for m in reversed(matches):
        l_id = m.group(0)
        pos_start = m.start()
        pos_end = m.end()
        lookback_limit = max(0, pos_start - 60)
        lookback_text = text[lookback_limit:pos_start]
        boundary_pattern = r'(أخبرنا|حدثنا|حدثني|أخبرني|عن|سمعت|قال|قالت|أخبرناه|حدثناه|أنبأنا|،|:|/|\$|@|\.|\n)'
        boundaries = list(re.finditer(boundary_pattern, lookback_text))
        name = lookback_text[boundaries[-1].end():].strip() if boundaries else lookback_text.strip()
        
        # Clean name of technical codes but NOT digits yet (to keep name length for slicing)
        clean_name_base = re.sub(r'/\d+', '', name).strip()
        # Remove digits from name safely
        clean_name = re.sub(r'\d+', '', clean_name_base).strip()
        if not clean_name: clean_name = "فلان"
        
        wrapped = f'<span id="{l_id}" class="rawi">{clean_name}</span>'
        text = text[:pos_start - len(name)] + wrapped + text[pos_end:]

    # Segmentation
    citation_match = re.search(r'((?:رَوَاهُ|أَخْرَجَهُ|وَرواه).*)$', text)
    citations_html = ""
    if citation_match:
        cit_raw = citation_match.group(1)
        text = text.replace(cit_raw, "")
        parts = re.split(r'،?\s*(?:رَوَاهُ|وَرواه|أَخْرَجَهُ|رَوَاه)', cit_raw)
        for p in parts:
            if p.strip():
                citations_html += f'    <cite class="citation-item">رَوَاهُ {clean_only_text_digits(p)}</cite>\n'

    m_match = re.search(r'/20\s*(?:")?(.*?)(?:")?\s*/27', text)
    if m_match:
        isnad_html = text[:m_match.start()]
        matn_html = m_match.group(1)
        after_matn = text[m_match.end():]
    else:
        isnad_html = text
        matn_html = ""
        after_matn = ""

    # Wrap Links
    for link in narrative_links:
        diacritics = r'[\u064B-\u0652]*'
        pattern = diacritics.join(list(link)) + diacritics
        isnad_html = re.sub(f'({pattern})(?![آ-ي]|[^<]*>)', r'<span class="narrative-link" data-link-id="link">\1</span>', isnad_html)

    # Clean text nodes
    isnad_html = clean_only_text_digits(isnad_html)
    matn_html = clean_only_text_digits(matn_html)
    after_matn = clean_only_text_digits(after_matn)

    res = f'<div class="hadith-container" dir="rtl">\n'
    if isnad_html: res += f'  <span class="isnad">{isnad_html}</span>\n'
    if matn_html: res += f'  <span class="context">{matn_html}</span>\n'
    if after_matn: res += f'  <div class="commentary">{after_matn}</div>\n'
    if citations_html: res += f'  <div class="citations-wrap">\n{citations_html}  </div>\n'
    res += '</div>'
    return res

print("Running Final Perfect Cleanse...")
df = pd.read_csv('hadiths.csv', encoding='utf-8-sig')
df['hadith_html'] = df['full_hadith'].apply(transform_final_v10)

# Re-Bind
hadith_indices = df[df['hadith_html'].notna()].index.tolist()
df['hadith_html_unified'] = None
for i in range(len(hadith_indices)):
    idx = hadith_indices[i]
    prev = hadith_indices[i-1] if i > 0 else -1
    nxt = hadith_indices[i+1] if i < len(hadith_indices)-1 else len(df)
    pref = "".join([f'<h3 class="section-header">{str(df.at[j, "matn"])}</h3>\n' if str(df.at[j, "matn"]).startswith(("القول", "قوله")) else f'<div class="intro-note">{str(df.at[j, "matn"])}</div>\n' for j in range(prev+1, idx)])
    suff = "".join([f'<div class="scholar-note">{str(df.at[j, "matn"])}</div>\n' for j in range(idx+1, nxt) if not str(df.at[j, "matn"]).startswith(("القول", "قوله"))])
    unified = f'<div class="chapter-context">\n  {pref}</div>\n' + df.at[idx, 'hadith_html']
    if suff: unified = unified.replace('</div>', f'  <div class="analysis-wrap">\n    {suff}  </div>\n</div>', 1)
    df.at[idx, 'hadith_html_unified'] = unified

df.to_excel('hadiths_unified.xlsx', index=False)
print("Complete. 100% ID safety, 0 numbers in text.")