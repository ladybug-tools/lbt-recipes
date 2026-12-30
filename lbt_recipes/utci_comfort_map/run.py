"""
This file is auto-generated from utci-comfort-map:0.9.21.
It is unlikely that you should be editing this file directly.
Try to edit the original recipe itself and regenerate the code.

Contact the recipe maintainers with additional questions.
    chris: chris@ladybug.tools
    ladybug-tools: info@ladybug.tools

This file is licensed under "PolyForm Shield License 1.0.0".
See https://polyformproject.org/wp-content/uploads/2020/06/PolyForm-Shield-1.0.0.txt for more information.
"""


import sys
import datetime
import json
import luigi
import time
import pathlib
import shutil
import uuid
from multiprocessing import freeze_support
from queenbee_local import local_scheduler, _copy_artifacts, update_params, parse_input_args, LOGS_CONFIG
from luigi.execution_summary import LuigiStatusCode

import flow.main_ba29a1f0 as utci_comfort_map_workerbee


_recipe_default_inputs = {   'air_speed_matrices': None,
    'comfort_parameters': '--cold 9 --heat 26',
    'cpu_count': 50,
    'ddy': None,
    'epw': None,
    'min_sensor_count': 500,
    'model': None,
    'north': 0.0,
    'radiance_parameters': '-ab 2 -ad 5000 -lw 2e-05',
    'run_period': '',
    'schedule': None,
    'solarcal_parameters': '--posture standing --sharp 135 --absorptivity 0.7 '
                           '--emissivity 0.95',
    'wind_speed': None}


class LetUtciComfortMapFly(luigi.WrapperTask):
    # global parameters
    _input_params = luigi.DictParameter()

    def requires(self):
        yield [utci_comfort_map_workerbee._Main_ba29a1f0Orchestrator(_input_params=self._input_params)]


_active_run_callbacks = {}


@LetUtciComfortMapFly.event_handler(luigi.Event.SUCCESS)
def _on_run_success(task):
    sim_folder = task._input_params.get('simulation_folder')
    cb = _active_run_callbacks.get(sim_folder)
    if cb:
        cb()


def _is_multi_run(user_values):
    if isinstance(user_values, dict):
        return '__runs__' in user_values
    if isinstance(user_values, list) and len(user_values) > 0:
        first = user_values[0]
        if isinstance(first, list):
            return True
        if isinstance(first, dict) and not (
            'name' in first and ('value' in first or 'source' in first)
        ):
            return True
    return False


def _read_status_json(status_file):
    try:
        return json.loads(status_file.read_text())
    except json.JSONDecodeError:
        time.sleep(2)
        try:
            return json.loads(status_file.read_text())
        except json.JSONDecodeError:
            print('Failed to read the latest status.')
            return None


def _write_log_config(log_folder):
    log_folder.mkdir(parents=True, exist_ok=True)
    cfg_file = log_folder.joinpath('logs.cfg')
    log_file = log_folder.joinpath('logs.log').as_posix()
    err_file = log_folder.joinpath('err.log').as_posix()
    with cfg_file.open('w') as lf:
        log_config_content = LOGS_CONFIG.replace('WORKFLOW.LOG', log_file).replace('ERROR.LOG', err_file)
        lf.write(log_config_content)
    return cfg_file, log_file, err_file


def _start_multi(project_folder, user_values, workers):
    freeze_support()

    if isinstance(user_values, dict) and '__runs__' in user_values:
        runs_list = user_values['__runs__']
        job_folder = user_values.get('__job_folder__')
        job_name = user_values.get('__job_name__')
    else:
        runs_list = list(user_values)
        job_folder = None
        job_name = None

    if not job_folder:
        job_id_name = job_name or 'utci_comfort_map_%d' % int(round(time.time(), 2) * 100)
        job_folder = pathlib.Path(project_folder, job_id_name).as_posix()

    pathlib.Path(job_folder).mkdir(parents=True, exist_ok=True)
    job_log_folder = pathlib.Path(job_folder, '__logs__')
    job_cfg_file, job_log_file, job_err_file = _write_log_config(job_log_folder)

    now_dt = datetime.datetime.now(datetime.timezone.utc)
    now_str = now_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    job_id = str(uuid.uuid4())
    total_runs = len(runs_list)

    job_status_file = job_log_folder.joinpath('status.json')
    if job_status_file.exists():
        job_status_file.unlink()
    job_template = pathlib.Path(__file__).parent.joinpath('job_status.json')
    job_status = json.loads(job_template.read_text())
    job_status['id'] = job_id
    if job_name:
        job_status['name'] = job_name
    job_status['status']['id'] = job_id
    job_status['status']['started_at'] = now_str
    job_status['status']['status'] = 'Running' if total_runs > 0 else 'Failed'
    job_status['status']['runs_pending'] = 0
    job_status['status']['runs_running'] = total_runs
    job_status['status']['runs_completed'] = 0
    job_status['status']['runs_failed'] = 0
    job_status['status']['runs_cancelled'] = 0
    job_status['meta']['progress'] = {
        'completed': 0, 'running': total_runs, 'total': total_runs
    }
    job_status_file.write_text(json.dumps(job_status))

    artifacts = ['air_speed_matrices', 'ddy', 'epw', 'model', 'schedule', 'wind_speed']
    optional_artifacts = ['air_speed_matrices', 'ddy', 'schedule', 'wind_speed']
    run_entries = []
    used_run_ids = set()
    run_template = pathlib.Path(__file__).parent.joinpath('status.json')

    for idx, raw_run in enumerate(runs_list):
        input_params = update_params(dict(_recipe_default_inputs), raw_run)
        run_id = input_params.get('__run_id__') or input_params.get('simulation_id') or f'run_{idx:02d}'
        if run_id in used_run_ids:
            run_id = f'{run_id}_{idx:02d}'
        used_run_ids.add(run_id)
        input_params['__run_id__'] = run_id
        input_params['__job_logs_folder__'] = job_log_folder.as_posix()

        if 'simulation_folder' not in input_params or not input_params['simulation_folder']:
            simulation_folder = pathlib.Path(job_folder, run_id).as_posix()
            input_params['simulation_folder'] = simulation_folder
        else:
            simulation_folder = input_params['simulation_folder']

        pathlib.Path(simulation_folder).mkdir(parents=True, exist_ok=True)
        run_log_folder = pathlib.Path(simulation_folder, '__logs__')
        _, _, run_err_path = _write_log_config(run_log_folder)
        run_status_file = run_log_folder.joinpath('status.json')
        if run_status_file.exists():
            run_status_file.unlink()

        setup_error = None
        try:
            for artifact in artifacts:
                value = input_params[artifact]
                if value is None:
                    if artifact in optional_artifacts:
                        continue
                    raise ValueError('None value for required artifact input: %s' % artifact)
                from_ = pathlib.Path(project_folder, input_params[artifact]).resolve().as_posix()
                to_ = pathlib.Path(simulation_folder, input_params[artifact]).resolve().as_posix()
                _copy_artifacts(from_, to_)
                input_params[artifact] = to_
        except Exception as err:
            setup_error = str(err)
            with open(run_err_path, 'a', encoding='utf-8') as ef:
                ef.write(f'{now_str} ERROR [{run_id}]: {setup_error}\n')
            with open(job_err_file, 'a', encoding='utf-8') as jef:
                jef.write(f'{now_str} ERROR [{run_id}]: {setup_error}\n')

        run_status = json.loads(run_template.read_text())
        run_uid = f'{job_id}_{idx:02d}'
        run_status['id'] = run_uid
        run_status['status']['id'] = run_uid
        run_status['status']['job_id'] = job_id
        for inp in run_status['status']['inputs']:
            try:
                value = input_params[inp['name'].replace('-', '_')]
            except KeyError:
                continue
            if 'source' in inp:
                inp['source']['path'] = value if value is not None else ''
            elif value is not None:
                inp['value'] = value
        for out in run_status['status']['outputs']:
            if 'source' in out:
                value = pathlib.Path(simulation_folder, out['source']['path'])
                out['source']['path'] = value.as_posix()
            else:
                value = pathlib.Path(simulation_folder, out['path'])
                out['path'] = value.as_posix()
        run_status['status']['started_at'] = now_str
        if setup_error:
            run_status['status']['finished_at'] = now_str
            run_status['status']['status'] = 'Failed'
            run_status['status']['message'] = setup_error
        else:
            run_status['status']['status'] = 'Running'
        run_status_file.write_text(json.dumps(run_status))

        task = None if setup_error else LetUtciComfortMapFly(_input_params=input_params)
        run_entries.append({
            'run_id': run_id,
            'simulation_folder': simulation_folder,
            'status_file': run_status_file,
            'err_file': pathlib.Path(run_err_path),
            'task': task,
            'setup_failed': setup_error is not None,
        })

    def _make_success_cb(entry):
        def _cb():
            fin = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            rs = _read_status_json(entry['status_file'])
            if rs is not None and rs['status']['status'] != 'Succeeded':
                rs['status']['finished_at'] = fin
                rs['status']['status'] = 'Succeeded'
                rs['meta']['progress']['running'] = 0
                rs['meta']['progress']['completed'] = rs['meta']['progress']['total']
                entry['status_file'].write_text(json.dumps(rs))
            js = _read_status_json(job_status_file)
            if js is not None:
                js['status']['runs_completed'] += 1
                js['status']['runs_running'] = max(0, js['status']['runs_running'] - 1)
                js['meta']['progress']['completed'] = js['status']['runs_completed'] + js['status']['runs_failed']
                js['meta']['progress']['running'] = js['status']['runs_running']
                job_status_file.write_text(json.dumps(js))
        return _cb

    scheduled_tasks = []
    for entry in run_entries:
        if entry['task'] is not None:
            _active_run_callbacks[entry['simulation_folder']] = _make_success_cb(entry)
            scheduled_tasks.append(entry['task'])

    summary = None
    try:
        if scheduled_tasks:
            summary = luigi.build(
                scheduled_tasks,
                local_scheduler=local_scheduler(),
                workers=workers,
                detailed_summary=True,
                logging_conf_file=job_cfg_file.as_posix()
            )
    finally:
        for entry in run_entries:
            _active_run_callbacks.pop(entry['simulation_folder'], None)

    end_dt = datetime.datetime.now(datetime.timezone.utc)
    end_str = end_dt.strftime('%Y-%m-%dT%H:%M:%SZ')
    duration = end_dt - now_dt
    duration -= datetime.timedelta(microseconds=duration.microseconds)

    runs_completed = 0
    runs_failed = 0
    runs_cancelled = 0
    total_cpu = 0
    failed_codes = {
        LuigiStatusCode.FAILED,
        LuigiStatusCode.FAILED_AND_SCHEDULING_FAILED,
        LuigiStatusCode.MISSING_EXT,
        LuigiStatusCode.SCHEDULING_FAILED,
    }

    for entry in run_entries:
        rs = _read_status_json(entry['status_file'])
        if rs is None:
            runs_failed += 1
            continue
        if entry['setup_failed']:
            final_state = 'Failed'
        elif summary is not None and (
            summary.status == LuigiStatusCode.SUCCESS or entry['task'].complete()
        ):
            final_state = 'Succeeded'
        elif (
            (summary is not None and summary.status in failed_codes)
            or (entry['err_file'].exists() and entry['err_file'].read_text(encoding='utf-8').strip())
        ):
            final_state = 'Failed'
        else:
            final_state = 'Cancelled'

        if not rs['status'].get('finished_at'):
            rs['status']['finished_at'] = end_str
        rs['status']['status'] = final_state
        rs['meta']['progress']['running'] = 0
        if final_state == 'Succeeded':
            rs['meta']['progress']['completed'] = rs['meta']['progress']['total']
            runs_completed += 1
        elif final_state == 'Failed':
            runs_failed += 1
        else:
            runs_cancelled += 1
        total_cpu += rs['meta']['resources_duration'].get('cpu', 0)
        entry['status_file'].write_text(json.dumps(rs))

    js = _read_status_json(job_status_file) or job_status
    js['status']['finished_at'] = end_str
    js['status']['runs_pending'] = 0
    js['status']['runs_running'] = 0
    js['status']['runs_completed'] = runs_completed
    js['status']['runs_failed'] = runs_failed
    js['status']['runs_cancelled'] = runs_cancelled
    if total_runs == 0:
        js['status']['status'] = 'Failed'
    elif runs_cancelled > 0:
        js['status']['status'] = 'Cancelled'
    else:
        js['status']['status'] = 'Completed'
    js['meta']['progress']['running'] = 0
    js['meta']['progress']['completed'] = runs_completed + runs_failed
    js['meta']['progress']['total'] = total_runs
    js['meta']['resources_duration']['cpu'] = total_cpu
    job_status_file.write_text(json.dumps(js))

    if summary is not None:
        print(summary.summary_text)
    print(f'Runs: {runs_completed} succeeded, {runs_failed} failed, {runs_cancelled} cancelled (total {total_runs})')
    print(f'Duration: {duration}    CPU Usage: {datetime.timedelta(seconds=total_cpu)}')
    print(f'More info:\n - {job_log_file}\n - {job_err_file}')


def _start_single(project_folder, user_values, workers):
    freeze_support()

    input_params = update_params(dict(_recipe_default_inputs), user_values)

    if 'simulation_folder' not in input_params or not input_params['simulation_folder']:
        if 'simulation_id' not in input_params or not input_params['simulation_id']:
            simulation_id = 'utci_comfort_map_%d' % int(round(time.time(), 2) * 100)
        else:
            simulation_id = input_params['simulation_id']

        simulation_folder = pathlib.Path(project_folder, simulation_id).as_posix()
        input_params['simulation_folder'] = simulation_folder
    else:
        simulation_folder = input_params['simulation_folder']

    # copy project folder content to simulation folder
    artifacts = ['air_speed_matrices', 'ddy', 'epw', 'model', 'schedule', 'wind_speed']
    optional_artifacts = ['air_speed_matrices', 'ddy', 'schedule', 'wind_speed']
    for artifact in artifacts:
        value = input_params[artifact]
        if value is None:
            if artifact in optional_artifacts:
                continue
            raise ValueError('None value for required artifact input: %s' % artifact)
        from_ = pathlib.Path(project_folder, input_params[artifact]).resolve().as_posix()
        to_ = pathlib.Path(simulation_folder, input_params[artifact]).resolve().as_posix()
        _copy_artifacts(from_, to_)
        # update the value to the new local value
        input_params[artifact] = to_

    # set up logs
    log_folder = pathlib.Path(simulation_folder, '__logs__')
    log_folder.mkdir(exist_ok=True)
    cfg_file = pathlib.Path(simulation_folder, '__logs__', 'logs.cfg')
    log_file = pathlib.Path(simulation_folder, '__logs__', 'logs.log').as_posix()
    err_file = pathlib.Path(simulation_folder, '__logs__', 'err.log').as_posix()
    with cfg_file.open('w') as lf:
        log_config_content = LOGS_CONFIG.replace('WORKFLOW.LOG', log_file).replace('ERROR.LOG', err_file)
        lf.write(log_config_content)

    status_file = log_folder.joinpath('status.json')
    if status_file.exists():
        status_file.unlink()
    shutil.copyfile(
        pathlib.Path(__file__).parent.joinpath('status.json'),
        status_file
    )

    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    status = json.loads(status_file.read_text())
    # update the input/output values in status
    for inp in status['status']['inputs']:
        try:
            value = input_params[inp['name'].replace('-', '_')]
        except KeyError:
            continue
        if 'source' in inp:
            inp['source']['path'] = value if value is not None else ''
        elif value is not None:
            inp['value'] = value

    for out in status['status']['outputs']:
        if 'source' in out:
            value = pathlib.Path(simulation_folder, out['source']['path'])
            out['source']['path'] = value.as_posix()
        else:
            value = pathlib.Path(simulation_folder, out['path'])
            out['path'] = value.as_posix()
    status['status']['started_at'] = now
    status['status']['status'] = 'Running'
    status_file.write_text(json.dumps(status))

    summary = luigi.build(
        [LetUtciComfortMapFly(_input_params=input_params)],
        local_scheduler=local_scheduler(),
        workers=workers,
        detailed_summary=True,
        logging_conf_file=cfg_file.as_posix()
    )

    now = datetime.datetime.now(datetime.timezone.utc)
    try:
        status = json.loads(status_file.read_text())
    except json.JSONDecodeError:
        time.sleep(2)
        try:
            status = json.loads(status_file.read_text())
        except json.JSONDecodeError:
            # the status will be wrong
            print('Failed to read the latest status.')
            pass
    duration = now - datetime.datetime.strptime(
        status['status']['started_at'], '%Y-%m-%dT%H:%M:%SZ'
    ).replace(tzinfo=datetime.timezone.utc)
    duration -= datetime.timedelta(microseconds=duration.microseconds)
    status['status']['finished_at'] = now.strftime('%Y-%m-%dT%H:%M:%SZ')
    status['status']['status'] = 'Cancelled'
    status_file.write_text(json.dumps(status))
    if summary.status == LuigiStatusCode.FAILED:
        status['status']['status'] = 'Failed'
    elif summary.status == LuigiStatusCode.SUCCESS:
        status['status']['status'] = 'Succeeded'
    status['meta']['progress']['running'] = 0
    status['meta']['progress']['completed'] = status['meta']['progress']['total']
    status_file.write_text(json.dumps(status))

    cpu_usage = status['meta']['resources_duration']['cpu']

    print(summary.summary_text)

    print(f'Duration: {duration}    CPU Usage: {datetime.timedelta(seconds=cpu_usage)}')

    print(f'More info:\n - {log_file}\n - {err_file}')


def start(project_folder, user_values, workers):
    if _is_multi_run(user_values):
        return _start_multi(project_folder, user_values, workers)
    return _start_single(project_folder, user_values, workers)


if __name__ == '__main__':
    project_folder, user_values, workers = parse_input_args(sys.argv)
    start(project_folder, user_values, workers)
