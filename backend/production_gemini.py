"""Install process-wide pacing in the dedicated production server only."""
from functools import wraps
from threading import Lock

from ai_request_pacer import production_pacer

_install_lock = Lock()
_installed = False


def install_production_gemini():
    """Call before importing application modules or constructing SDK clients."""
    global _installed
    from google import genai
    from google.genai import models, types
    from importlib.metadata import version

    with _install_lock:
        if _installed:
            return
        if version('google-genai') != '3.0.0':
            raise RuntimeError('Production SDK integration requires google-genai 3.0.0; revalidate before upgrading.')
        original_init = genai.Client.__init__
        original_generate = models.Models.generate_content

        @wraps(original_init)
        def paced_init(self, *args, **kwargs):
            # All inspected production constructors use keyword arguments.
            if args:
                raise TypeError('Production Gemini clients require keyword arguments.')
            options = kwargs.get('http_options')
            if options is None:
                options = types.HttpOptions()
            elif isinstance(options, dict):
                options = types.HttpOptions.model_validate(options)
            elif not isinstance(options, types.HttpOptions):
                raise TypeError('Unsupported Gemini HTTP options.')
            kwargs['http_options'] = options.model_copy(update={
                'retry_options': types.HttpRetryOptions(attempts=1)
            })
            return original_init(self, **kwargs)

        @wraps(original_generate)
        def paced_generate(self, *args, **kwargs):
            config = kwargs.get('config')
            # Reject per-call HTTP overrides that could bypass client policy.
            if isinstance(config, dict):
                has_override = any(
                    config.get(key) is not None
                    for key in ('http_options', 'httpOptions')
                )
            else:
                has_override = (
                    getattr(config, 'http_options', None)
                    is not None
                )

            if has_override:
                raise ValueError('Per-generation HTTP overrides are disabled in production.')
            if args:
                raise TypeError('Generation requires keyword arguments.')
            return production_pacer.execute(original_generate, self, **kwargs)

        genai.Client.__init__ = paced_init
        models.Models.generate_content = paced_generate
        _installed = True
