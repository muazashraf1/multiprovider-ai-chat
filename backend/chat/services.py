import os
import time
import json
import logging
from openai import OpenAI
from anthropic import Anthropic
import google.generativeai as genai

logger = logging.getLogger(__name__)

def is_key_valid(key, provider_name):
    """
    Checks if an API key is valid (i.e. not empty and not the default placeholder).
    """
    if not key:
        return False
    key = key.strip()
    if not key or key.lower().startswith("your_") or "placeholder" in key.lower():
        return False
    return True

class AIServiceException(Exception):
    pass

class LLMProviderService:
    @staticmethod
    def get_openai_stream(messages, api_key):
        if not is_key_valid(api_key, "OpenAI"):
            raise AIServiceException("OpenAI API key is missing or invalid.")
        try:
            client = OpenAI(api_key=api_key)
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                stream=True
            )
            for chunk in response:
                if chunk.choices and len(chunk.choices) > 0:
                    yield chunk.choices[0].delta.content or ""
        except Exception as e:
            logger.error(f"OpenAI Stream Error: {e}")
            raise AIServiceException(f"OpenAI service error: {str(e)}")

    @staticmethod
    def get_claude_stream(messages, api_key):
        if not is_key_valid(api_key, "Claude"):
            raise AIServiceException("Claude API key is missing or invalid.")
        try:
            client = Anthropic(api_key=api_key)
            # Map roles: system message must be handled separately or formatted
            claude_messages = []
            system_prompt = ""
            for m in messages:
                if m['role'] == 'system':
                    system_prompt = m['content']
                else:
                    # Claude only supports 'user' and 'assistant' roles
                    role = m['role'] if m['role'] in ['user', 'assistant'] else 'user'
                    claude_messages.append({"role": role, "content": m['content']})
            
            kwargs = {
                "model": "claude-3-5-haiku-20241022",
                "max_tokens": 1024,
                "messages": claude_messages,
                "stream": True
            }
            if system_prompt:
                kwargs["system"] = system_prompt

            response = client.messages.create(**kwargs)
            for event in response:
                if event.type == "content_block_delta":
                    yield event.delta.text or ""
        except Exception as e:
            logger.error(f"Claude Stream Error: {e}")
            raise AIServiceException(f"Claude service error: {str(e)}")

    @staticmethod
    def get_gemini_stream(messages, api_key):
        if not is_key_valid(api_key, "Gemini"):
            raise AIServiceException("Gemini API key is missing or invalid.")
        try:
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("gemini-3.5-flash")
            
            # Map Django messages to Gemini contents structure
            # Gemini roles: 'user' and 'model'
            contents = []
            for m in messages:
                role = 'user' if m['role'] in ['user', 'system'] else 'model'
                contents.append({
                    "role": role,
                    "parts": [{"text": m['content']}]
                })
            
            response = model.generate_content(contents, stream=True)
            for chunk in response:
                yield chunk.text or ""
        except Exception as e:
            logger.error(f"Gemini Stream Error: {e}")
            raise AIServiceException(f"Gemini service error: {str(e)}")

    @staticmethod
    def get_openrouter_stream(messages, api_key):
        if not is_key_valid(api_key, "OpenRouter"):
            raise AIServiceException("OpenRouter API key is missing or invalid.")
        try:
            client = OpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=api_key
            )
            # Use Llama-3 8B free model
            response = client.chat.completions.create(
                model="meta-llama/llama-3-8b-instruct:free",
                messages=messages,
                stream=True
            )
            for chunk in response:
                if chunk.choices and len(chunk.choices) > 0:
                    yield chunk.choices[0].delta.content or ""
        except Exception as e:
            logger.error(f"OpenRouter Stream Error: {e}")
            raise AIServiceException(f"OpenRouter service error: {str(e)}")

    @staticmethod
    def get_mock_stream(provider_name, prompt):
        """
        Simulated streaming response when no valid keys are available.
        This provides a smooth development experience without API keys.
        """
        mock_responses = {
            "openai": f"**[MOCK OPENAI]** Hello! I am OpenAI's GPT-4o model. Since no valid API keys are configured, I am running in local simulation mode. You asked: '{prompt}'",
            "claude": f"**[MOCK CLAUDE]** Hello! I am Claude 3.5 Sonnet. This is a local simulation since no Anthropic API key was detected. You asked: '{prompt}'",
            "gemini": f"**[MOCK GEMINI]** Greetings! I am Google Gemini 1.5. I am responding via the simulated stream. You asked: '{prompt}'",
            "openrouter": f"**[MOCK OPENROUTER]** Hello! I am a Llama 3 model running on OpenRouter. Since no OpenRouter API key is configured, I am running in local simulation mode. You asked: '{prompt}'"
        }
        response_text = mock_responses.get(provider_name.lower(), f"**[MOCK PROVIDER]** Simulated response to: {prompt}")
        
        # Stream it word by word
        words = response_text.split(" ")
        for word in words:
            time.sleep(0.08)  # simulate network latency
            yield word + " "


class UnifiedChatManager:
    @classmethod
    def get_fallback_order(cls, requested_provider):
        providers = ['openai', 'claude', 'gemini', 'openrouter']
        if requested_provider not in providers:
            requested_provider = 'openai'
        
        # Primary is first, others follow
        order = [requested_provider]
        for p in providers:
            if p not in order:
                order.append(p)
        return order

    @classmethod
    def get_chat_stream(cls, provider, messages, prompt):
        """
        Main runner: Tries the requested provider. If it fails, falls back sequentially.
        If all providers fail (or keys are missing), it uses Mock mode for the requested provider.
        Yields JSON data chunks so the client can monitor stream events and fallback states.
        """
        fallback_chain = cls.get_fallback_order(provider)
        tried_providers = []
        active_provider = None
        stream = None
        was_fallback = False
        original_provider = provider

        # Attempt to find a working provider from the chain
        for current_provider in fallback_chain:
            tried_providers.append(current_provider)
            api_key = None
            
            if current_provider == 'openai':
                api_key = os.getenv('OPENAI_API_KEY')
                stream_func = lambda: LLMProviderService.get_openai_stream(messages, api_key)
            elif current_provider == 'claude':
                api_key = os.getenv('ANTHROPIC_API_KEY')
                stream_func = lambda: LLMProviderService.get_claude_stream(messages, api_key)
            elif current_provider == 'gemini':
                api_key = os.getenv('GEMINI_API_KEY')
                stream_func = lambda: LLMProviderService.get_gemini_stream(messages, api_key)
            elif current_provider == 'openrouter':
                api_key = os.getenv('OPENROUTER_API_KEY')
                stream_func = lambda: LLMProviderService.get_openrouter_stream(messages, api_key)

            try:
                # Test connection by fetching the first chunk, or just initializing the stream
                logger.info(f"Attempting to connect to provider: {current_provider}")
                
                # Check key validity before attempting heavy calls
                if not is_key_valid(api_key, current_provider):
                    raise AIServiceException(f"Missing API key for {current_provider}")
                
                # Initialize stream generator
                stream_gen = stream_func()
                
                # Retrieve the first chunk to ensure connection is valid
                # If this doesn't raise an exception, the provider is working
                first_chunk = next(stream_gen)
                
                # Successfully established connection
                active_provider = current_provider
                was_fallback = (active_provider != original_provider)
                
                # We rebuild the stream since we consumed the first chunk
                def reconstructed_stream():
                    yield first_chunk
                    for chunk in stream_gen:
                        yield chunk
                
                stream = reconstructed_stream()
                break
            except (StopIteration, AIServiceException, Exception) as e:
                logger.warning(f"Failed to use provider {current_provider}: {e}")
                continue

        # If no real provider worked, use Mock Mode of the originally requested provider
        if not stream:
            active_provider = original_provider
            was_fallback = False
            logger.info(f"All configured API clients failed. Starting simulated Mock Mode for {original_provider}.")
            stream = LLMProviderService.get_mock_stream(original_provider, prompt)

        # Yield metadata event to frontend before starting content stream
        # This tells the client which provider is actually handling the request
        yield json.dumps({
            "event": "info",
            "provider": active_provider,
            "original_provider": original_provider,
            "was_fallback": was_fallback,
            "tried_providers": tried_providers
        }) + "\n"

        # Now stream the actual content
        full_response = []
        for chunk in stream:
            if chunk:
                full_response.append(chunk)
                yield json.dumps({
                    "event": "content",
                    "text": chunk
                }) + "\n"

        # Stream completed event, sending the full compiled text and metadata for database save triggers
        yield json.dumps({
            "event": "done",
            "full_content": "".join(full_response),
            "provider": active_provider,
            "original_provider": original_provider,
            "was_fallback": was_fallback
        }) + "\n"
