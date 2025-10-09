from .models import Document, ChatSession, Message
from .rag_index import _get_persist_path, get_retriever, build_indexes_for_document, query_vector_db
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage, BaseMessage
from langchain_core.runnables.branch import RunnableBranch
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.messages.utils import count_tokens_approximately
from langchain_core.messages import trim_messages, AIMessage
from langchain.chat_models import init_chat_model
from pathlib import Path
from langchain_core.chat_history import InMemoryChatMessageHistory, BaseChatMessageHistory
from django.conf import settings
from langchain_core.messages import messages_from_dict, message_to_dict

_store = {}

class DjangoChatMessageHistory(BaseChatMessageHistory):
    def __init__(self, session_id):
        super().__init__()
        self.session_id = session_id
        self.chat_session = ChatSession.objects.get(pk=self.session_id)
        self.MAX_HISTORY = 80
        self._messages = self._load_message_history()

    def _load_message_history(self) -> list[BaseMessage]:
        """ Returns a list of BaseMessage for the current chat session """
        db_messages = Message.objects.filter(session=self.chat_session).order_by('created_at')

        # Create a dictionary of messages
        dict_messages = []
        for message in db_messages:
            if message.role == "user":
                dict_messages.append(HumanMessage(content=message.text))
            elif message.role == "assistant":
                dict_messages.append(AIMessage(content=message.text))
        
        # Trim history in cache to save RAM
        if len(dict_messages) > self.MAX_HISTORY:
            excess = len(dict_messages)-self.MAX_HISTORY
            
            del dict_messages[:excess]

        return dict_messages

    @property # Property sprawia, ze messages to atrybut nie metoda, wiec wywoluje sie ja bez nawiasów
    def messages(self) -> list[BaseMessage]:
        """ Returns a list of BaseMessage for the current chat session """
        return list(self._messages)

    def add_messages(self, messages: list[BaseMessage]) -> None:
        """ Adds a list of BaseMessages to the database """
        for message in messages:
            if isinstance(message, HumanMessage):
                Message.objects.create(
                    session=self.chat_session,
                    role="user",
                    text=message.content
                )

            elif isinstance(message, AIMessage):
                Message.objects.create(
                    session=self.chat_session,
                    role="assistant",
                    text=message.content
                )

            # Add to class _messages for quick access
            self._messages.append(message)

        # Trim history in cache to save RAM
        if len(self._messages) > self.MAX_HISTORY:
            excess = len(self._messages)-self.MAX_HISTORY
            
            del self._messages[:excess]

    def clear(self)->None:
        """ Delete all messages in the DB for current chat session """
        Message.objects.filter(session=self.chat_session).delete()
        self._messages = []


def ensure_index(document: Document) -> bool:
    """
    Check if index for the document exists in indexes folder
    """
    path = Path(_get_persist_path(document))
    
    if not path.is_dir() or not any(path.iterdir()):
        # Rebuild indexes
        try:
            build_indexes_for_document(document)
        except Exception as e:
            print(f"Ensure index error: {e}")
            return False

    try:
        results = query_vector_db(document, "test", k=1)
    except Exception as e:
        print(f"Ensure index error: {e}")
        return False

    if results == []:
        return False

    return True
    
def get_context(payload) -> str:
    question = payload.get('input', "")
    document = payload.get('document')

    # Get related chunks for user's question
    retriever = get_retriever(document, k=settings.NUM_CONTEXT_CHUNKS)
    related_chunks = retriever.invoke(question)

    # No related documents regard this question -> don't call LLM
    if len(related_chunks) <= 0:
        payload['no_context'] = True
        return payload
    
    texts = []
    pages = set()
    for chunk in related_chunks:
        pages.add(chunk.metadata['page_from'])
        pages.add(chunk.metadata['page_to'])
        texts.append(chunk.page_content)

    payload['context'] = "\n".join(texts)
    payload['context_pages'] = sorted(pages)

    return payload

def count_tokens(messages):
    return count_tokens_approximately(messages)

def trim_history(payload):
    current_limit = int(128000*0.8)
    chat_history = payload.get("chat_history", [])

    trimmed = trim_messages(
        chat_history,
        max_tokens=current_limit,
        token_counter=count_tokens,
        strategy='last',
        include_system=False,
        start_on="human",
    )
    payload['chat_history'] = trimmed

    return payload

def get_history(session_id: str):
    """
    Return chat history for current session
    """ 
    # return _store.setdefault(session_id, InMemoryChatMessageHistory())
    return DjangoChatMessageHistory(session_id)

def return_doc(payload, config):
    configurable = config.get("configurable", {})
    doc_pk = configurable.get('doc_pk')
    try:
        doc = Document.objects.get(pk=doc_pk)
        payload['document'] = doc
    except Document.DoesNotExist:
        payload['no_document'] = True

    return payload

def respond_no_context(payload, config=None):
    text = "PDF does not include an answer to your question."
    return {"output": AIMessage(content=text)}

def respond_no_document(payload, config=None):
    text = "Sorry, document not found."
    return {"output": AIMessage(content=text)}

def build_prompt_with_payload(payload, config):
    messages = []

    # Download data
    user_question = payload.get("input", "")
    context = payload.get("context", "")
    context_pages = payload.get("context_pages", "")

    # Add system prompt
    messages.append(SystemMessage(content='You are a helpful assistant. Answer shortly.'))
    messages.append(SystemMessage(content=f"Use ONLY this context to answer:\n\n{context}\n\n"))
    messages.append(SystemMessage(content=f"Context was found on pages: {context_pages}. Always return them in your answer"))

    # Add chat history
    for message in payload['chat_history']:
        messages.append(message)

    # Add current question
    messages.append(HumanMessage(content=user_question))

    # Add whole conversation to payload
    payload['messages'] = messages

    return payload

def run_model_with_payload(payload, config):
    # Init model
    model = init_chat_model("gpt-4o-mini", model_provider="openai", temperature=0)

    # Download history and current user's question
    messages = payload.get("messages", [])
    output = model.invoke(messages, config=config)

    return {
        "output": output,
        "context_pages": payload.get("context_pages", [])
    }

def chat_model(user, user_input: str, document: Document):
    # Ensure if index exists
    if not ensure_index(document):
        # AIMessage(content="Error: cannot build index")
        return {'content': 'Error'}

    # Create or find chat session 
    chat_session, created = ChatSession.objects.get_or_create(
        document=document,
        user=user,
        defaults={"title": f"{user.username}-{document.title}"}
    )

    cfg = {"configurable": {"session_id": int(chat_session.pk), "doc_pk": document.pk, "chat_session": chat_session}}

    # Branch in chain - if no context, don't ask LLM
    check_if_context = RunnableBranch(
        (lambda payload, config: payload.get('no_context', False), RunnableLambda(respond_no_context)),
        RunnableLambda(trim_history) | RunnableLambda(build_prompt_with_payload) | RunnableLambda(run_model_with_payload)
    )

    # Branch in chain - check if document exists
    check_if_document = RunnableBranch(
        (lambda payload, config: payload.get('no_document', False), RunnableLambda(respond_no_document)),
        RunnableLambda(get_context) | check_if_context # Continuation of the chain
    )

    # Start of the chain (process after getting question)
    starting_chain = RunnableLambda(return_doc) | check_if_document

    chat_llm = RunnableWithMessageHistory(
        starting_chain, get_history,
        history_messages_key="chat_history", # Tagname from payload
        input_messages_key="input",
        output_messages_key="output"
    )

    # while True:
    #     user_input = input("User: ")
    #     if user_input == "quit":
    #         break
    #     else:
    #         result = chat_llm.invoke({"input": user_input}, config=cfg)
    #         print(f"AI: {result['output'].content}")
    #         print(f"Source page numbers: {result['context_pages']}")


    result = chat_llm.invoke({"input": user_input}, config=cfg)
    return {
        "content": result['output'].content,
        "context_pages": result['context_pages']
    }