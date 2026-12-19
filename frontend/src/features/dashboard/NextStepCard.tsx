import { ArrowRightOutlined } from '@ant-design/icons'
import { Button } from 'antd'

export type NextStep = {
  label: string
  path: string | null
}

type NextStepCardProps = {
  project?: string
  step: NextStep
  onContinue: () => void
}

export function NextStepCard({ step, project, onContinue }: NextStepCardProps) {
  return (
    <section className="studio-hero">
      <small>CLIPATLAS　/　STUDIO 1.3</small>
      <h1 title={project}>{project ?? '开始新项目'}</h1>
      <p>{project ? '继续下一步' : '先创建一个项目，再导入素材或准备旁白。'}</p>
      <Button className="hero-cta" size="large" onClick={onContinue}>
        {step.label} <ArrowRightOutlined />
      </Button>
    </section>
  )
}
