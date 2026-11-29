pipeline {
    agent any
    options {
        disableConcurrentBuilds()
        skipDefaultCheckout()
        timeout(time: 15, unit: 'MINUTES')
    }
    triggers {
        pollSCM('H/2 * * * *')
    }
    stages {
        stage('Checkout main') {
            steps {
                checkout scm
            }
        }
        stage('Check delivery tools') {
            steps {
                sh 'docker version --format "{{.Server.Version}}"'
                sh 'kubectl version --client'
                withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
                    sh '''
                        set +x
                        test "$(kubectl config current-context)" = idea-validator
                        kubectl --context idea-validator --request-timeout=10s get namespace idea-validator -o name
                    '''
                }
            }
        }
        stage('Preview commit image tags') {
            steps {
                // A10 will call --push with the scoped GHCR credential and add deploy and smoke.
                sh 'scripts/push_images.sh --dry-run'
            }
        }
    }
}
