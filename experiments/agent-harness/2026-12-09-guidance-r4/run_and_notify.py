import json, pathlib, subprocess, sys
root = pathlib.Path(__file__).resolve().parent
if (root / 'go.status.json').exists() or (root / 'go.jsonl').exists():
    sys.exit('Refusing duplicate trial')
with (root / 'launch.lock').open('x') as f:
    f.write('One launch only\n')
rc = subprocess.call([sys.executable, str(root / 'run_trial.py'), '--start'], cwd=root)
try:
    s = json.loads((root / 'go.status.json').read_text(encoding='utf-8'))
except (OSError, ValueError):
    s = {}
r = s.get('result') or {}
if s.get('state') == 'finished':
    outcome = '已构建 agent.exe' if s.get('executable') else '未生成 agent.exe'
    if r.get('is_error') or r.get('errors') or s.get('exit') != 0:
        outcome += '；运行异常或额度受限'
    body = f"R4 单组 DS 已结束。{outcome}。耗时 {s.get('seconds', '?')} 秒；独立验收尚未进行。"
else:
    body = f'R4 启动器已退出（{rc}），未取得完整结束状态，请检查日志。'
helper = pathlib.Path.home() / 'projects/bili-flight/tools/aling_bark.py'
with (root / 'bark.log').open('w', encoding='utf-8') as out:
    nrc = subprocess.call([sys.executable, str(helper), 'send', '--title', 'Go R4 · DS 实验结束', '--body', body, '--group', 'Qi 实验', '--event', 'go-mini-agent-20261209-guidance-r4-finished'], stdout=out, stderr=subprocess.STDOUT)
(root / 'notification.json').write_text(json.dumps({'bark_exit': nrc, 'runner_exit': rc}, indent=2), encoding='utf-8')
