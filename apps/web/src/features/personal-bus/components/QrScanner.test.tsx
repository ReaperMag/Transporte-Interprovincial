import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { QrScanner } from './QrScanner';

type MockStream = {
  stream: MediaStream;
  stop: ReturnType<typeof vi.fn>;
};

function createStream(): MockStream {
  const stop = vi.fn();
  const track = { stop } as unknown as MediaStreamTrack;
  return {
    stream: { getTracks: () => [track] } as unknown as MediaStream,
    stop,
  };
}

describe('QrScanner camera lifecycle', () => {
  let container: HTMLDivElement;
  let root: Root | undefined;
  let getUserMedia: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    Object.defineProperty(globalThis, 'IS_REACT_ACT_ENVIRONMENT', {
      configurable: true,
      value: true,
    });
    container = document.createElement('div');
    document.body.append(container);
    root = createRoot(container);
    getUserMedia = vi.fn();
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: { getUserMedia },
    });
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue();
  });

  afterEach(() => {
    if (root) act(() => root?.unmount());
    root = undefined;
    container.remove();
    vi.restoreAllMocks();
  });

  async function render(active: boolean, enabled: boolean): Promise<void> {
    await act(async () => {
      root?.render(<QrScanner active={active} enabled={enabled} onCode={async () => undefined} />);
      await Promise.resolve();
      await Promise.resolve();
    });
  }

  it('stops the current stream when deactivated and reacquires it when reactivated', async () => {
    const first = createStream();
    const second = createStream();
    getUserMedia.mockResolvedValueOnce(first.stream).mockResolvedValueOnce(second.stream);

    await render(true, true);
    expect(getUserMedia).toHaveBeenCalledTimes(1);
    expect(container.querySelector('video')?.srcObject).toBe(first.stream);

    await render(false, false);
    expect(first.stop).toHaveBeenCalledTimes(1);
    expect(container.querySelector('video')?.srcObject).toBeNull();

    await render(true, true);
    expect(getUserMedia).toHaveBeenCalledTimes(2);
    expect(container.querySelector('video')?.srcObject).toBe(second.stream);

    act(() => {
      root?.unmount();
      root = undefined;
    });
    expect(second.stop).toHaveBeenCalledTimes(1);
  });

  it('stops a late stream after rapid deactivation and reactivation', async () => {
    const first = createStream();
    const second = createStream();
    let resolveFirst!: (stream: MediaStream) => void;
    let resolveSecond!: (stream: MediaStream) => void;
    getUserMedia
      .mockImplementationOnce(
        () =>
          new Promise<MediaStream>((resolve) => {
            resolveFirst = resolve;
          }),
      )
      .mockImplementationOnce(
        () =>
          new Promise<MediaStream>((resolve) => {
            resolveSecond = resolve;
          }),
      );

    await render(true, true);
    await render(false, false);
    await render(true, true);
    expect(getUserMedia).toHaveBeenCalledTimes(2);

    await act(async () => {
      resolveFirst(first.stream);
      resolveSecond(second.stream);
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(first.stop).toHaveBeenCalledTimes(1);
    expect(container.querySelector('video')?.srcObject).toBe(second.stream);

    act(() => {
      root?.unmount();
      root = undefined;
    });
    expect(second.stop).toHaveBeenCalledTimes(1);
  });
});
