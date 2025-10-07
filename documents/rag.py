from .models import Document, ChatSession, Message
from .rag_index import _get_persist_path, get_retriever, build_indexes_for_document, query_vector_db
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_core.runnables.branch import RunnableBranch
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.messages.utils import count_tokens_approximately
from langchain_core.messages import trim_messages, AIMessage
from langchain.chat_models import init_chat_model
from pathlib import Path
from langchain_core.chat_history import InMemoryChatMessageHistory
from django.conf import settings

_store = {}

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
    return _store.setdefault(session_id, InMemoryChatMessageHistory())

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

    # Add chat history to messages
    chat_history = payload.get("chat_history", [])
    for message in chat_history:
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
    input = payload.get('input', "")

    # Get the chat session
    configurable = config.get("configurable", [])
    chat_session = configurable.get("chat_session", "")

    # Save messages to db
    Message.objects.create(
        session=chat_session,
        role="user",
        text=input,
    )

    Message.objects.create(
        session=chat_session,
        role="assistant",
        text=output.content,
        sources=payload.get("context_pages", [])
    )

    return {
        "output": output,
        "context_pages": payload.get("context_pages", [])
    }

def chat_model(user, document: Document):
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

    cfg = {"configurable": {"session_id": "abc123", "doc_pk": document.pk, "chat_session": chat_session}}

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

    while True:
        user_input = input("User: ")
        if user_input == "quit":
            break
        else:
            result = chat_llm.invoke({"input": user_input}, config=cfg)
            print(f"AI: {result['output'].content}")
            print(f"Source page numbers: {result['context_pages']}")