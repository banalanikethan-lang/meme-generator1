import streamlit as st
import os
import base64
import json
import requests
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from openai import OpenAI
from googleapiclient.discovery import build
import time
import platform

# Page configuration
st.set_page_config(
    page_title="Meme Generator",
    page_icon="😂",
    layout="wide"
)

# Custom CSS for better UI and responsiveness
st.markdown("""
<style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        padding-left: 1rem;
        padding-right: 1rem;
    }
    .stButton > button {
        width: 100%;
    }
    .grid-container {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
        grid-gap: 10px;
    }
    .grid-item {
        border: 1px solid #ddd;
        border-radius: 5px;
        padding: 10px;
    }
    @media (max-width: 768px) {
        .grid-container {
            grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
        }
    }
</style>
""", unsafe_allow_html=True)

# API Configuration
OPENAI_API_KEY = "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"
GOOGLE_API_KEY = "AIzaSyBBfKHhsP9ei1zp7XbjLXIpmydL4kp2BM4"
SEARCH_ENGINE_ID = "b5e3a884f68b44400"  # Default search engine ID

# Initialize APIs
openai_client = OpenAI(api_key=OPENAI_API_KEY)

# Initialize session state
if 'selected_image' not in st.session_state:
    st.session_state.selected_image = None
if 'caption' not in st.session_state:
    st.session_state.caption = ""
if 'generated_meme' not in st.session_state:
    st.session_state.generated_meme = None
if 'current_page' not in st.session_state:
    st.session_state.current_page = "Home"
if 'search_results' not in st.session_state:
    st.session_state.search_results = []
if 'template_images' not in st.session_state:
    st.session_state.template_images = []
if 'template_cache' not in st.session_state:
    st.session_state.template_cache = {}

# Indian languages support
INDIAN_LANGUAGES = {
    "en": "English",
    "hi": "Hindi",
    "bn": "Bengali",
    "te": "Telugu",
    "ta": "Tamil",
    "mr": "Marathi",
    "gu": "Gujarati",
    "kn": "Kannada",
    "ml": "Malayalam",
    "pa": "Punjabi",
    "or": "Odia",
    "as": "Assamese",
    "ur": "Urdu"
}

# ===== API FUNCTIONS =====

def search_images(query, num_images=10):
    """Search for images using Google Custom Search API"""
    try:
        # Check cache first
        cache_key = f"{query}_{num_images}"
        if cache_key in st.session_state.template_cache:
            return st.session_state.template_cache[cache_key]
            
        service = build("customsearch", "v1", developerKey=GOOGLE_API_KEY)
        
        result = service.cse().list(
            q=query,
            cx=SEARCH_ENGINE_ID,
            searchType="image",
            num=min(num_images, 10),
            imgType="photo",
            imgSize="MEDIUM",
            safe="active"
        ).execute()
        
        images = []
        if 'items' in result:
            for item in result['items']:
                images.append({
                    'link': item['link'],
                    'title': item.get('title', ''),
                    'snippet': item.get('snippet', '')
                })
        
        # Cache results
        st.session_state.template_cache[cache_key] = images
        return images
    except Exception as e:
        return []

def generate_caption(image_base64):
    """Generate caption using OpenAI API"""
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Generate a funny, witty caption for this meme image. Keep it short, relatable, and humorous. Make it perfect for social media sharing."
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}
                        }
                    ]
                }
            ],
            max_tokens=100
        )
        return response.choices[0].message.content
    except Exception as e:
        st.error(f"Caption generation failed: {str(e)}")
        return "Generated caption here!"

def translate_text(text, target_language='hi'):
    """Translate text using OpenAI"""
    try:
        language_name = INDIAN_LANGUAGES.get(target_language, target_language)
        
        response = openai_client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": f"You are a translator. Translate the text to {language_name}. Only respond with the translated text, nothing else."},
                {"role": "user", "content": text}
            ],
            max_tokens=200
        )
        return response.choices[0].message.content
    except Exception as e:
        st.error(f"Translation failed: {str(e)}")
        return text

def get_system_font():
    """Get appropriate system font for better language support"""
    system = platform.system()
    if system == 'Windows':
        font_path = 'C:/Windows/Fonts/segoeui.ttf'  # Segoe UI supports many languages
    elif system == 'Darwin':  # macOS
        font_path = '/System/Library/Fonts/Supplemental/Arial.ttf'
    else:  # Linux
        font_path = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    return font_path

def add_text_to_image(image, text, font_size=40, text_color="white", position="top", outline=True, 
                     outline_color="black", bold=True, opacity=1.0, outline_width=3, rotation=0, shadow_offset=2):
    """Add text overlay to image with advanced styling"""
    try:
        # Create a higher resolution copy for text rendering
        scale_factor = 2
        high_res = image.resize((image.width * scale_factor, image.height * scale_factor), Image.LANCZOS)
        
        draw = ImageDraw.Draw(high_res)
        img_width, img_height = high_res.size
        
        # Load system font for better language support
        try:
            font_path = get_system_font()
            font = ImageFont.truetype(font_path, font_size * scale_factor)
        except:
            font = ImageFont.load_default()
        
        # Split text into lines with better wrapping
        max_width = int(img_width * 0.8)
        lines = []
        words = text.split()
        current_line = ""
        
        for word in words:
            test_line = current_line + (" " if current_line else "") + word
            bbox = draw.textbbox((0, 0), test_line, font=font)
            line_width = bbox[2] - bbox[0]
            
            if line_width <= max_width:
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line)
                    current_line = word
                else:
                    lines.append(word)
        
        if current_line:
            lines.append(current_line)
        
        # Calculate positioning
        line_height = (font_size * scale_factor) + 10
        total_text_height = len(lines) * line_height
        
        if position in ["top", "top-left", "top-right"]:
            start_y = 20 * scale_factor
        elif position in ["bottom", "bottom-left", "bottom-right"]:
            start_y = img_height - total_text_height - (20 * scale_factor)
        else:
            start_y = (img_height - total_text_height) // 2
        
        # Color mapping
        color_map = {
            "white": (255, 255, 255),
            "black": (0, 0, 0),
            "red": (255, 0, 0),
            "blue": (0, 0, 255),
            "yellow": (255, 255, 0),
            "green": (0, 255, 0),
            "orange": (255, 165, 0),
            "purple": (128, 0, 128)
        }
        
        text_color_rgb = color_map.get(text_color.lower(), (255, 255, 255))
        outline_color_rgb = color_map.get(outline_color.lower(), (0, 0, 0))
        
        # Draw each line with improved rendering
        for i, line in enumerate(lines):
            bbox = draw.textbbox((0, 0), line, font=font)
            text_width = bbox[2] - bbox[0]
            
            if position in ["top-left", "bottom-left"]:
                x = 20 * scale_factor
            elif position in ["top-right", "bottom-right"]:
                x = img_width - text_width - (20 * scale_factor)
            else:
                x = (img_width - text_width) // 2
            
            y = start_y + (i * line_height)
            
            # Draw shadow
            if shadow_offset > 0:
                draw.text((x + shadow_offset * scale_factor, y + shadow_offset * scale_factor), line, font=font, fill=(0, 0, 0))
            
            # Draw thicker outline for clarity
            if outline:
                for adj_x in range(-outline_width - 1, outline_width + 2):
                    for adj_y in range(-outline_width - 1, outline_width + 2):
                        if adj_x != 0 or adj_y != 0:
                            draw.text((x + adj_x, y + adj_y), line, font=font, fill=outline_color_rgb)
            
            # Draw main text
            draw.text((x, y), line, font=font, fill=text_color_rgb)
        
        # Resize back to original size with high quality resampling
        final_image = high_res.resize((image.width, image.height), Image.LANCZOS)
        
        return final_image
    except Exception as e:
        st.error(f"Error adding text to image: {str(e)}")
        return image

def load_template_images():
    """Load template meme images with progress bar"""
    # Popular meme templates
    popular_memes = [
        "drake meme template",
        "distracted boyfriend meme template",
        "woman yelling at cat meme template",
        "surprised pikachu meme template",
        "this is fine dog meme template",
        "expanding brain meme template",
        "change my mind meme template",
        "one does not simply meme template",
        "success kid meme template",
        "doge meme template"
    ]
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    all_images = []
    total = len(popular_memes)
    
    for i, meme in enumerate(popular_memes):
        status_text.text(f"Loading {meme} templates... ({i+1}/{total})")
        images = search_images(meme, num_images=5)
        all_images.extend(images)
        progress_bar.progress((i + 1) / total)
        time.sleep(0.1)  # Small delay to show progress
    
    status_text.text("Templates loaded!")
    return all_images

# ===== UI COMPONENTS =====

def create_navigation():
    """Create navigation bar"""
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("🏠 Home", key="nav_home", use_container_width=True):
            st.session_state.current_page = "Home"
            st.rerun()
    
    with col2:
        if st.button("🎭 Templates", key="nav_templates", use_container_width=True):
            st.session_state.current_page = "Templates"
            st.rerun()
    
    with col3:
        if st.button("✏️ Edit", key="nav_edit", use_container_width=True):
            st.session_state.current_page = "Edit"
            st.rerun()

def create_search_bar():
    """Create search bar for meme templates"""
    col1, col2 = st.columns([4, 1])
    
    with col1:
        search_query = st.text_input(
            "Search for meme templates",
            placeholder="🔍 Search for meme templates (e.g., drake meme, funny cat, surprised pikachu)..."
        )
    
    with col2:
        search_clicked = st.button("🔍 Search", type="primary", use_container_width=True)
    
    if search_clicked and search_query:
        with st.spinner("Searching for images..."):
            st.session_state.search_results = search_images(search_query, num_images=20)
            if st.session_state.search_results:
                st.success(f"Found {len(st.session_state.search_results)} images!")
            else:
                st.warning("No images found. Try a different search term.")
    
    return search_query, search_clicked

# ===== PAGE FUNCTIONS =====

def show_home_page():
    """Display home page"""
    st.header("🏠 Welcome to Meme Generator")
    st.write("Create amazing memes with AI-powered captions and customization options!")
    
    # Search bar
    search_query, search_clicked = create_search_bar()
    
    # Quick start guide
    st.subheader("🚀 Quick Start Guide")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("""
        **1. Find a Template**
        - Search for templates above
        - Browse our Templates page
        - Upload your own image
        """)
    
    with col2:
        st.markdown("""
        **2. Add Captions**
        - Write your own text
        - Generate AI captions
        - Translate to Indian languages
        """)
    
    with col3:
        st.markdown("""
        **3. Share & Download**
        - Download your meme
        - Share on social media
        - Create more memes!
        """)
    
    # Show trending section
    st.subheader("🔥 Popular Meme Templates")
    popular_searches = [
        "drake pointing meme", "distracted boyfriend", "woman yelling at cat",
        "surprised pikachu", "this is fine dog", "expanding brain"
    ]
    
    # Create 2 rows of 3 buttons each
    for row in range(2):
        cols = st.columns(3)
        for col_idx, search_term in enumerate(popular_searches[row*3:(row+1)*3]):
            with cols[col_idx]:
                if st.button(f"🔍 {search_term}", key=f"popular_{row}_{col_idx}", use_container_width=True):
                    with st.spinner("Searching for images..."):
                        st.session_state.search_results = search_images(search_term, num_images=10)
                        if st.session_state.search_results:
                            st.success(f"Found {len(st.session_state.search_results)} images!")
                            st.rerun()
                        else:
                            st.warning("No images found for this template.")
    
    # Display search results if any
    if st.session_state.search_results:
        st.subheader("🔍 Search Results")
        
        # Display in a grid
        cols = st.columns(4)
        for idx, img_data in enumerate(st.session_state.search_results[:12]):
            with cols[idx % 4]:
                try:
                    response = requests.get(img_data['link'], timeout=5)
                    if response.status_code == 200:
                        img = Image.open(BytesIO(response.content))
                        st.image(img, caption=f"Image {idx+1}", use_container_width=True)
                        if st.button(f"Select & Edit", key=f"select_{idx}", use_container_width=True):
                            st.session_state.selected_image = img
                            st.session_state.current_page = "Edit"
                            st.rerun()
                except Exception as e:
                    pass  # Skip failed images

def show_templates_page():
    """Display templates page"""
    st.header("🎭 Meme Templates")
    st.write("Browse our collection of popular meme templates!")
    
    # Search bar
    search_query, search_clicked = create_search_bar()
    
    # Template categories
    categories = {
        "🔥 Trending": [
            "drake pointing meme", "distracted boyfriend meme", "woman yelling at cat meme"
        ],
        "😂 Classic": [
            "success kid meme", "grumpy cat meme", "philosoraptor meme"
        ],
        "🎭 Reaction": [
            "facepalm meme", "eye roll meme", "shocked face meme"
        ]
    }
    
    tabs = st.tabs(list(categories.keys()))
    
    for tab_idx, (category, templates) in enumerate(categories.items()):
        with tabs[tab_idx]:
            st.markdown(f"### {category} Templates")
            
            # Create 1 row of 3 buttons
            cols = st.columns(3)
            for idx, template in enumerate(templates):
                with cols[idx % 3]:
                    if st.button(f"🔍 Search '{template}'", key=f"{category}_{idx}", use_container_width=True):
                        with st.spinner("Searching for images..."):
                            st.session_state.search_results = search_images(template, num_images=10)
                            if st.session_state.search_results:
                                st.success(f"Found {len(st.session_state.search_results)} images!")
                                st.rerun()
                            else:
                                st.warning("No images found for this template.")
    
    # Display all template images
    if not st.session_state.template_images:
        with st.spinner("Loading templates..."):
            st.session_state.template_images = load_template_images()
    
    if st.session_state.template_images:
        st.subheader("📚 All Templates")
        
        # Display in a grid of 5 columns
        cols = st.columns(5)
        for idx, img_data in enumerate(st.session_state.template_images[:100]):
            with cols[idx % 5]:
                try:
                    response = requests.get(img_data['link'], timeout=5)
                    if response.status_code == 200:
                        img = Image.open(BytesIO(response.content))
                        st.image(img, caption=f"Template {idx+1}", use_container_width=True)
                        if st.button(f"Use", key=f"template_{idx}", use_container_width=True):
                            st.session_state.selected_image = img
                            st.session_state.current_page = "Edit"
                            st.rerun()
                except Exception:
                    pass  # Skip failed images silently
    else:
        st.warning("Failed to load templates. Please try again later.")

def show_edit_page():
    """Display edit page"""
    st.header("✏️ Create Your Meme")
    
    # Layout with columns
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.subheader("📸 Choose Your Image")
        
        # Option to upload a new image
        uploaded_file = st.file_uploader("Upload your own image", type=['jpg', 'jpeg', 'png', 'gif'])
        
        if uploaded_file is not None:
            try:
                image = Image.open(uploaded_file)
                st.image(image, caption="Uploaded Image", use_container_width=True)
                st.session_state.selected_image = image
            except Exception as e:
                st.error(f"Could not load image: {str(e)}")
        
        # Option to search for templates
        st.markdown("### 🔍 Or search for templates")
        search_query = st.text_input("Search for meme templates", key="edit_search")
        if st.button("Search Templates", key="edit_search_btn", use_container_width=True):
            with st.spinner("Searching for images..."):
                results = search_images(search_query, num_images=8)
                if results:
                    st.success(f"Found {len(results)} images!")
                    
                    # Display in a grid
                    cols = st.columns(4)
                    for idx, img_data in enumerate(results[:8]):
                        with cols[idx % 4]:
                            try:
                                response = requests.get(img_data['link'], timeout=5)
                                if response.status_code == 200:
                                    img = Image.open(BytesIO(response.content))
                                    st.image(img, caption=f"Image {idx+1}", use_container_width=True)
                                    if st.button(f"Select", key=f"edit_select_{idx}", use_container_width=True):
                                        st.session_state.selected_image = img
                                        st.rerun()
                            except Exception:
                                pass  # Skip failed images silently
                else:
                    st.warning("No images found. Try a different search term.")
    
    with col2:
        st.subheader("✍ Add Your Caption")
        
        if st.session_state.selected_image:
            st.image(st.session_state.selected_image, caption="Selected Image", use_container_width=True)
            
            # Caption input
            caption_method = st.radio("Choose caption method:", ["✍ Write Your Own", "🤖 AI Generated"])
            
            if caption_method == "✍ Write Your Own":
                user_caption = st.text_area("Enter your caption:", placeholder="Enter your funny caption here...")
                if user_caption:
                    st.session_state.caption = user_caption
            
            else:  # AI Generated
                if st.button("🤖 Generate AI Caption", use_container_width=True):
                    with st.spinner("Generating AI caption..."):
                        try:
                            buffered = BytesIO()
                            st.session_state.selected_image.save(buffered, format="PNG")
                            img_base64 = base64.b64encode(buffered.getvalue()).decode()
                            
                            ai_caption = generate_caption(img_base64)
                            st.session_state.caption = ai_caption
                            st.success("AI caption generated!")
                        except Exception as e:
                            st.error(f"AI caption generation failed: {str(e)}")
            
            # Display current caption
            if st.session_state.caption:
                st.text_area("Current Caption:", value=st.session_state.caption, height=100, disabled=True)
                
                # Language translation
                st.subheader("🌍 Translate Caption")
                target_lang = st.selectbox(
                    "Select language:", 
                    list(INDIAN_LANGUAGES.keys()),
                    format_func=lambda x: INDIAN_LANGUAGES.get(x, x)
                )
                
                if st.button("🔄 Translate", use_container_width=True):
                    with st.spinner("Translating..."):
                        translated_text = translate_text(st.session_state.caption, target_lang)
                        st.session_state.caption = translated_text
                        st.success(f"Translated to {INDIAN_LANGUAGES.get(target_lang, target_lang)}!")
                
                # Caption customization
                st.subheader("🎨 Customize Caption Style")
                
                # Get image dimensions for dynamic font sizing
                img_width, img_height = st.session_state.selected_image.size
                max_dimension = max(img_width, img_height)
                
                # Dynamic font size range
                min_font_size = max(1, int(max_dimension * 0.02))
                max_font_size = min(100, int(max_dimension * 0.15))
                default_font_size = int(max_dimension * 0.05)
                
                col_font, col_pos = st.columns(2)
                
                with col_font:
                    font_size = st.slider(
                        "Font Size", 
                        min_value=min_font_size, 
                        max_value=max_font_size, 
                        value=default_font_size
                    )
                    text_color = st.selectbox("Text Color", ["white", "black", "red", "blue", "yellow", "green", "orange", "purple"])
                    outline_color = st.selectbox("Outline Color", ["black", "white", "red", "blue", "yellow", "green"])
                
                with col_pos:
                    text_position = st.selectbox("Text Position", ["top", "bottom", "center", "top-left", "top-right", "bottom-left", "bottom-right"])
                    outline = st.checkbox("Add Text Outline", value=True)
                    shadow_offset = st.slider("Shadow Offset", 0, 10, 2)
                
                # Generate meme
                if st.button("🎭 Create Meme", type="primary", use_container_width=True):
                    with st.spinner("Creating your meme..."):
                        try:
                            meme_image = add_text_to_image(
                                st.session_state.selected_image,
                                st.session_state.caption,
                                font_size=font_size,
                                text_color=text_color,
                                position=text_position,
                                outline=outline,
                                outline_color=outline_color,
                                shadow_offset=shadow_offset
                            )
                            st.session_state.generated_meme = meme_image
                            st.success("Meme created successfully!")
                        except Exception as e:
                            st.error(f"Meme creation failed: {str(e)}")
        else:
            st.info("👆 Please upload an image or select a template first")

# ===== DISPLAY GENERATED MEME =====

def display_generated_meme():
    """Display the generated meme with download and sharing options"""
    if st.session_state.generated_meme:
        st.divider()
        st.header("🎉 Your Meme is Ready!")
        
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.image(st.session_state.generated_meme, caption="Your Generated Meme", use_container_width=True)
        
        # Meme actions
        col1, col2, col3 = st.columns(3)
        
        with col1:
            # Download functionality
            buffered = BytesIO()
            st.session_state.generated_meme.save(buffered, format="PNG")
            img_data = buffered.getvalue()
            
            st.download_button(
                label="📥 Download Meme",
                data=img_data,
                file_name="my_meme.png",
                mime="image/png",
                type="primary",
                use_container_width=True
            )
        
        with col2:
            # Rating system
            st.subheader("⭐ Rate Your Meme")
            rating = st.slider("Rate this meme (1-5 stars)", 1, 5, 3)
            if st.button("Submit Rating", use_container_width=True):
                st.success(f"Thanks for rating! You gave {rating} stars ⭐")
        
        with col3:
            # Share options
            st.subheader("📱 Share Your Meme")
            
            share_cols = st.columns(3)
            with share_cols[0]:
                if st.button("📱 WhatsApp", use_container_width=True):
                    st.markdown("[Share on WhatsApp](https://wa.me/?text=Check%20out%20this%20awesome%20meme%20I%20created!)", unsafe_allow_html=True)
            
            with share_cols[1]:
                if st.button("📘 Facebook", use_container_width=True):
                    st.markdown("[Share on Facebook](https://www.facebook.com/sharer/sharer.php?u=your-meme-url)", unsafe_allow_html=True)
            
            with share_cols[2]:
                if st.button("🐦 Twitter", use_container_width=True):
                    st.markdown("[Share on Twitter](https://twitter.com/intent/tweet?text=Check%20out%20this%20meme%20I%20created%20with%20Meme%20Generator!)", unsafe_allow_html=True)

# ===== MAIN APPLICATION =====

def main():
    st.title("Meme Generator")
    
    # Create navigation below title
    create_navigation()
    
    # Route to appropriate page
    page = st.session_state.current_page
    
    if page == "Templates":
        show_templates_page()
    elif page == "Edit":
        show_edit_page()
    else:  # Home page
        show_home_page()
    
    # Display generated meme if available
    display_generated_meme()

if __name__ == "__main__":
    main() 
