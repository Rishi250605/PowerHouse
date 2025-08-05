import streamlit as st
import asyncio
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import logging

from agents.chat_agent import ChatAgent
from agents.company_matcher import CompanyMatcher
from config import Config

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Page configuration
st.set_page_config(
    page_title="Smart News Chatbot",
    page_icon="📰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better UI
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1f4e79;
        text-align: center;
        margin-bottom: 2rem;
    }
    .chat-message {
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .user-message {
        background-color: #e3f2fd;
        border-left: 4px solid #2196f3;
    }
    .bot-message {
        background-color: #f5f5f5;
        border-left: 4px solid #4caf50;
    }
    .source-link {
        font-size: 0.8rem;
        color: #666;
        text-decoration: none;
    }
</style>
""", unsafe_allow_html=True)

class SmartNewsChatbot:
    def __init__(self):
        self.chat_agent = None
        self.company_matcher = CompanyMatcher()
        self.initialize_session_state()
        
    def initialize_session_state(self):
        """Initialize Streamlit session state variables"""
        if 'messages' not in st.session_state:
            st.session_state.messages = []
        if 'chat_agent' not in st.session_state:
            st.session_state.chat_agent = None
        if 'initialized' not in st.session_state:
            st.session_state.initialized = False

    @st.cache_resource
    def get_chat_agent(_self, model_tier: str) -> ChatAgent:
        """Get or create chat agent (cached for performance)"""
        return ChatAgent(model_tier=model_tier)

    def render_sidebar(self) -> Dict[str, Any]:
        """Render sidebar with configuration options"""
        st.sidebar.header("⚙️ Configuration")
        
        # Model selection
        model_options = {
            "Fastest": "llama3.2:latest",
            "Day-to-day": "llama3.2:latest", 
            "Advanced": "deepseek-r1:14b"
        }
        
        selected_tier = st.sidebar.selectbox(
            "🤖 Select AI Model",
            options=list(model_options.keys()),
            index=1,
            help="Choose the AI model based on your needs"
        )
        
        # Output style selection
        output_styles = [
            "Formal business summary",
            "Casual conversation style",
            "Quick bullet points"
        ]
        
        selected_style = st.sidebar.selectbox(
            "📝 Output Style",
            options=output_styles,
            index=0,
            help="Choose how you want the news to be presented"
        )
        
        # News settings
        st.sidebar.subheader("📰 News Settings")
        max_articles = st.sidebar.slider(
            "Max articles per company",
            min_value=5,
            max_value=20,
            value=10,
            help="Maximum number of recent articles to fetch"
        )
        
        days_back = st.sidebar.slider(
            "News from last N days",
            min_value=1,
            max_value=30,
            value=7,
            help="How many days back to search for news"
        )
        
        # System status
        st.sidebar.subheader("📊 System Status")
        
        # Check Ollama status
        if st.sidebar.button("🔄 Check Ollama Status"):
            with st.sidebar:
                with st.spinner("Checking Ollama..."):
                    try:
                        agent = self.get_chat_agent(selected_tier)
                        status = agent.check_ollama_status()
                        if status:
                            st.success("✅ Ollama is running")
                        else:
                            st.error("❌ Ollama not available")
                    except Exception as e:
                        st.error(f"❌ Error: {str(e)}")
        
        return {
            'model_tier': selected_tier,
            'output_style': selected_style,
            'max_articles': max_articles,
            'days_back': days_back
        }

    def render_chat_interface(self, config: Dict[str, Any]):
        """Render main chat interface"""
        st.markdown('<h1 class="main-header">📰 Smart News Chatbot</h1>', unsafe_allow_html=True)
        
        # Introduction
        with st.expander("ℹ️ How to use this chatbot", expanded=False):
            st.markdown("""
            **Welcome to Smart News Chatbot!** 🚀
            
            **What I can do:**
            - 📈 Get latest news about any company (e.g., "Tell me about Apple news")
            - 🔍 Search multiple companies at once (e.g., "News about Tesla and Microsoft")
            - 💬 Have casual conversations and answer questions
            - 🔧 Handle typos and suggest correct company names
            
            **Examples:**
            - "What's the latest news about Google?"
            - "Tell me about Apple and Microsoft recent developments"
            - "Hi, how are you?"
            - "What happened with Tesla this week?"
            """)
        
        # Chat messages container
        chat_container = st.container()
        
        # Display chat history
        with chat_container:
            for message in st.session_state.messages:
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])
                    if "sources" in message and message["sources"]:
                        st.markdown("**Sources:**")
                        for source in message["sources"][:3]:  # Limit to 3 sources
                            st.markdown(f"- [{source.get('title', 'News Article')}]({source.get('url', '#')})")

        # Chat input
        if prompt := st.chat_input("Ask me about company news or chat with me..."):
            # Add user message to chat history
            st.session_state.messages.append({"role": "user", "content": prompt})
            
            # Display user message
            with st.chat_message("user"):
                st.markdown(prompt)
            
            # Generate bot response
            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    try:
                        # Get or create chat agent
                        if not st.session_state.chat_agent or st.session_state.chat_agent.model_tier != config['model_tier']:
                            st.session_state.chat_agent = self.get_chat_agent(config['model_tier'])
                        
                        # Process user input
                        response = asyncio.run(
                            st.session_state.chat_agent.process_message(
                            message=prompt,
                            output_style=config['output_style'],
                            max_articles=config['max_articles'],
                            days_back=config['days_back']
                            )
                        )
                        
                        # Display response
                        st.markdown(response['content'])
                        
                        # Display sources if available
                        if response.get('sources'):
                            st.markdown("**Sources:**")
                            for source in response['sources'][:3]:
                                st.markdown(f"- [{source.get('title', 'News Article')}]({source.get('url', '#')})")
                        
                        # Add to chat history
                        st.session_state.messages.append({
                            "role": "assistant", 
                            "content": response['content'],
                            "sources": response.get('sources', [])
                        })
                        
                    except Exception as e:
                        error_msg = f"Sorry, I encountered an error: {str(e)}"
                        st.error(error_msg)
                        st.session_state.messages.append({"role": "assistant", "content": error_msg})

        # Clear chat button
        if st.button("🗑️ Clear Chat History"):
            st.session_state.messages = []
            st.rerun()

    def run(self):
        """Main application runner"""
        try:
            # Render sidebar and get configuration
            config = self.render_sidebar()
            
            # Render main chat interface
            self.render_chat_interface(config)
            
        except Exception as e:
            st.error(f"Application error: {str(e)}")
            logger.error(f"Application error: {str(e)}", exc_info=True)

# Main execution
if __name__ == "__main__":
    # Initialize and run the chatbot
    chatbot = SmartNewsChatbot()
    chatbot.run()