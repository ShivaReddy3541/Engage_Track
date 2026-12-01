from .llm_config import get_llm
from .vector_store import get_vector_store

class PlagiarismAgent:
    def __init__(self):
        self.llm = get_llm(temperature=0.0)
        self._vector_store = None

    @property
    def vector_store(self):
        if self._vector_store is None:
            self._vector_store = get_vector_store()
        return self._vector_store
        
    async def analyze_submission(self, student_id: str, assignment_text: str) -> dict:
        """
        Takes a student's assignment text, queries the Supabase vector store
        for semantic similarities, and uses the LLM to grade and detect plagiarism.
        """
        # 1. Search the Vector Database for similar documents (Retrieval)
        similar_docs = self.vector_store.similarity_search(assignment_text, k=3)
        
        # 2. Combine the retrieved context
        context_text = "\n\n".join([doc.page_content for doc in similar_docs])
        
        # 3. Construct the prompt for the LLM
        prompt = f"""
        You are an elite academic plagiarism detection and grading agent.
        
        STUDENT SUBMISSION:
        {assignment_text}
        
        DATABASE MATCHES (Potential Source Material):
        {context_text}
        
        INSTRUCTIONS:
        1. Compare the student submission against the database matches.
        2. Detect if the student copied or heavily paraphrased the source material.
        3. Provide a 'plagiarism_score' from 0 to 100.
        4. Provide a 'grade' out of 100 based on the quality of the work (assuming it is original).
        5. Provide a short 'justification' for your scores.
        
        Output MUST be valid JSON with keys: "plagiarism_score", "grade", "justification".
        """
        
        # 4. Generate the analysis
        response = await self.llm.ainvoke(prompt)
        
        try:
            import json
            # Extract JSON from the response (in case the LLM wraps it in markdown blocks)
            cleaned_response = response.content.replace("```json", "").replace("```", "").strip()
            result = json.loads(cleaned_response)
        except Exception as e:
            result = {
                "plagiarism_score": 0,
                "grade": 0,
                "justification": f"Failed to parse LLM response: {str(e)}"
            }
            
        return result
