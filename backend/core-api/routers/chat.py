from fastapi import APIRouter, Depends, HTTPException, Body
from pydantic import BaseModel
import os
from dependencies import get_current_user
from shared.models import User
from agents.vector_store import get_vector_store
from agents.llm_config import get_llm
from langchain_core.prompts import PromptTemplate

router = APIRouter(
    prefix="/chat",
    tags=["Chatbot"]
)

class ChatRequest(BaseModel):
    message: str

@router.post("")
def chat_with_bot(req: ChatRequest):
    """Handles chat messages with restricted context using RAG."""
    try:
        # 1. Retrieve context from PGVector
        vectorstore = get_vector_store()
        retriever = vectorstore.as_retriever(search_kwargs={"k": 3})
        
        # Fetch relevant chunks from the database
        docs = retriever.invoke(req.message)
        context = "\n\n".join([doc.page_content for doc in docs])
        
        # 2. Get the LangChain LLM
        llm = get_llm()
        
        # 3. Create the RAG Prompt
        system_prompt = (
            "You are a helpful assistant for the EngageAI project, an academic LMS portal.\n"
            "Your main role is to answer questions about the EngageAI workflow, features, and usage, "
            "as well as answer questions about course materials using the provided context.\n\n"
            "CONTEXT from Course Database:\n{context}\n\n"
            "CRITICAL RULES:\n"
            "1. Do NOT under any circumstances ask for, handle, or store login credentials, passwords, or personal security data.\n"
            "2. If asked ANY question not related to the project workflow, features, or course materials, politely decline to answer by saying EXACTLY: 'Please ask questions only related to the application or your courses.'\n"
            "3. When answering questions about how to find features, provide a clear, step-by-step navigation guide.\n"
            "4. Base your answers to course questions on the provided context."
        )
        
        prompt = PromptTemplate(
            template=system_prompt + "\n\nUser: {message}\nAssistant:",
            input_variables=["context", "message"]
        )
        
        # 4. Chain them together
        chain = prompt | llm
        
        # 5. Invoke the LLM
        response = chain.invoke({"context": context, "message": req.message})
        
        return {"response": response.content}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
