import json
import logging
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import viewsets, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Conversation, Message
from .serializers import (
    ConversationListSerializer, 
    ConversationDetailSerializer, 
    MessageSerializer
)
from .services import UnifiedChatManager

logger = logging.getLogger(__name__)

class ConversationViewSet(viewsets.ModelViewSet):
    queryset = Conversation.objects.all()
    
    def get_serializer_class(self):
        if self.action == 'retrieve':
            return ConversationDetailSerializer
        return ConversationListSerializer

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object_or_404_by_uuid()
        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)
        
    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object_or_404_by_uuid()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)
        
    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object_or_404_by_uuid()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    def get_object_or_404_by_uuid(self):
        pk = self.kwargs.get('pk')
        return get_object_or_404(Conversation, id=pk)


@api_view(['POST'])
def stream_chat(request):
    """
    POST API to stream chat completions and handle LLM fallbacks.
    Expects payload:
    {
        "conversation_id": "uuid" (optional),
        "prompt": "user message",
        "provider": "openai" | "claude" | "gemini" (required)
    }
    """
    data = request.data
    prompt = data.get('prompt')
    provider = data.get('provider')
    conversation_id = data.get('conversation_id')

    if not prompt:
        return Response({"error": "Prompt is required"}, status=status.HTTP_400_BAD_REQUEST)
    if not provider:
        return Response({"error": "Provider is required"}, status=status.HTTP_400_BAD_REQUEST)

    provider = provider.lower()
    if provider not in ['openai', 'claude', 'gemini', 'openrouter']:
        return Response({"error": "Invalid provider"}, status=status.HTTP_400_BAD_REQUEST)

    # 1. Fetch or create the conversation
    if conversation_id:
        try:
            conversation = Conversation.objects.get(id=conversation_id)
        except Conversation.DoesNotExist:
            return Response({"error": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND)
    else:
        # Create a new conversation, title will be auto-updated after the user prompt
        conversation = Conversation.objects.create(title="New Conversation")

    # 2. Save the user's message
    user_message = Message.objects.create(
        conversation=conversation,
        sender='user',
        content=prompt,
        provider=provider
    )

    # 3. Retrieve chat history in a format suitable for the LLMs
    # Standard format: list of dicts with 'role' (system/user/assistant) and 'content'
    # We will grab the last 10 messages to avoid hitting token limits
    history_messages = conversation.messages.all().order_by('created_at')
    
    # We build a list of chat message dicts for the service layer
    llm_history = []
    # System message defining assistant persona
    llm_history.append({
        "role": "system",
        "content": "You are a helpful, professional, and friendly AI assistant. Give concise and detailed formatting."
    })
    
    # Retrieve recent past history (up to last 10 messages)
    recent_past = list(conversation.messages.exclude(id=user_message.id).order_by('-created_at')[:10])
    recent_past.reverse()
    for msg in recent_past:
        llm_history.append({
            "role": "user" if msg.sender == 'user' else "assistant",
            "content": msg.content
        })
        
    # Append the current prompt
    llm_history.append({
        "role": "user",
        "content": prompt
    })

    # 4. Stream response generator
    def event_stream_generator():
        # Yield the conversation id first so the frontend knows which chat session is active
        yield f"data: {json.dumps({'event': 'conversation_id', 'conversation_id': str(conversation.id)})}\n\n"
        
        full_content = ""
        active_provider = provider
        was_fallback = False
        original_provider = provider
        
        try:
            # Consume from our Unified service manager
            for event_line in UnifiedChatManager.get_chat_stream(provider, llm_history, prompt):
                if not event_line.strip():
                    continue
                
                event_data = json.loads(event_line.strip())
                event_type = event_data.get('event')
                
                # Capture metadata when it comes in
                if event_type == 'info':
                    active_provider = event_data.get('provider', provider)
                    was_fallback = event_data.get('was_fallback', False)
                    original_provider = event_data.get('original_provider', provider)
                elif event_type == 'done':
                    full_content = event_data.get('full_content', '')
                
                # Stream the event to the client
                yield f"data: {event_line}\n\n"
                
            # Stream finished! Save assistant message to the database
            if full_content:
                Message.objects.create(
                    conversation=conversation,
                    sender='assistant',
                    content=full_content,
                    provider=active_provider,
                    original_provider=original_provider,
                    was_fallback=was_fallback
                )
                
                # If this conversation was newly created, set a descriptive title from user prompt
                if conversation.title == "New Conversation":
                    # Generate a clean title (e.g. first 30 chars of the prompt)
                    title_text = prompt.strip()
                    if len(title_text) > 40:
                        title_text = title_text[:37] + "..."
                    conversation.title = title_text
                    conversation.save()
                    
        except Exception as e:
            logger.error(f"Error in stream generator: {e}")
            error_data = json.dumps({"event": "error", "message": "An error occurred during streaming."})
            yield f"data: {error_data}\n\n"

    # Streaming response headers
    response = StreamingHttpResponse(event_stream_generator(), content_type='text/event-stream')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no' # Disable buffering for Nginx
    return response
