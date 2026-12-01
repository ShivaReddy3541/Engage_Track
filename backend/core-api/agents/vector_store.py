import os
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_postgres import PGVector
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from dotenv import load_dotenv

_CORE_API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_CORE_API_DIR, '.env'))

def get_embeddings():
    """Returns the Google Generative AI Embeddings model."""
    api_key = os.environ.get("GEMINI_API_KEY")
    return GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001", google_api_key=api_key)

def get_vector_store():
    """Initializes and returns the Supabase PGVector Store."""
    embeddings = get_embeddings()
    connection_string = os.environ.get("DATABASE_URL")
    try:
        from dns_fallback import get_safe_database_url
        connection_string = get_safe_database_url(connection_string)
    except Exception:
        pass
    
    # We use LangChain's PGVector to automatically connect to Supabase
    return PGVector(
        embeddings=embeddings,
        collection_name="course_materials",
        connection=connection_string,
        use_jsonb=True,
    )

def process_and_add_document(file_path: str):
    """
    Loads a document (PDF or Text), chunks it, and adds to the Supabase Vector Store.
    This demonstrates the RAG ingestion pipeline.
    """
    if file_path.endswith('.pdf'):
        loader = PyPDFLoader(file_path)
    else:
        loader = TextLoader(file_path)
        
    documents = loader.load()
    
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=100,
        length_function=len
    )
    
    chunks = text_splitter.split_documents(documents)
    
    vectorstore = get_vector_store()
    vectorstore.add_documents(chunks)
    
    return len(chunks)
